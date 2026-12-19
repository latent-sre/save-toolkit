# PCF deployment job

Prepare the job for a human release owner under `production-change-gate`. Follow the execution
limits in [cicd-github](../SKILL.md) and consult `stack-profile` before recommending runners,
infrastructure, runtimes, or identities.

## Contents

- [Preconditions and design](#preconditions-and-design)
- [Planning skeleton](#planning-skeleton)
- [Verification and rollback handoff](#verification-and-rollback-handoff)

## Preconditions and design

Rolling and shared-route blue-green deployments can both serve old and new versions at once.
Check compatibility with callers, shared data, and background work. If overlap is unsafe, use
`pcf-ops` to plan a cutover that prevents it. Neither strategy reverses migrations or external effects.

- Select an owner-approved runner group with foundation access, then filter by label.
  Pin and checksum-verify cf CLI v8. Pin Python and PyYAML in the managed environment
  available to `python3 -I`, which ignores user packages and `PYTHONPATH`.
- Verify the production environment's required reviewers, deployment branch or tag restrictions,
  and scoped credentials for a least-privilege PCF account in repository settings. Keep the job's
  event and branch guard. Naming the environment alone establishes no protection.
- A trusted `build` job uploads `app-build` containing `app.zip` and a reviewed, self-contained
  single-app `manifest.yml` without credentials or Docker images. Expose their SHA-256 digests as
  `app_sha256` and `manifest_sha256`. Have `verify-nonprod` test those inputs before promotion.
  A separate deploy workflow must retrieve and verify the attested inputs by digest.
- Disable shell tracing. Pass `CF_USERNAME` and `CF_PASSWORD` to `cf auth` through the environment
  and keep them out of command arguments.
- Prepare health checks, recovery commands, and release-readiness evidence. The human release
  owner must obtain approval for the exact change before execution.

## Planning skeleton

Follow the repository's action-version policy. Absent one, pin reviewed full commit SHAs as shown.

```yaml
deploy-prod:
  needs: [build, verify-nonprod]  # promote the exact tested build artifact; production environment reviewers gate execution
  if: github.event_name == 'push' && github.ref == 'refs/heads/main'
  runs-on: { group: <approved-pcf-runner-group>, labels: [self-hosted, pcf] }  # the group limits who may run it; labels select within it
  timeout-minutes: 20
  environment: production
  concurrency: { group: deploy-prod-<app>, cancel-in-progress: false }
  permissions: { contents: read }
  env:
    RELEASE_DIR: ${{ github.workspace }}/.pcf-release-${{ github.run_id }}-${{ github.run_attempt }}
    APP_NAME: <manifest application name>
  steps:
    - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
      with: { name: app-build, path: '${{ env.RELEASE_DIR }}' }
    - name: Verify release bytes and cf CLI v8
      shell: bash
      env:
        APP_SHA256: ${{ needs.build.outputs.app_sha256 }}
        MANIFEST_SHA256: ${{ needs.build.outputs.manifest_sha256 }}
      run: |
        set -euo pipefail
        [[ "$APP_SHA256" =~ ^[[:xdigit:]]{64}$ && "$MANIFEST_SHA256" =~ ^[[:xdigit:]]{64}$ ]]
        printf '%s  %s\n' "$APP_SHA256" "$RELEASE_DIR/app.zip" "$MANIFEST_SHA256" "$RELEASE_DIR/manifest.yml" | sha256sum --check --status
        python3 -I - "$RELEASE_DIR/manifest.yml" <<'PY'
        import os, sys
        try:
            import yaml
        except ImportError:
            raise SystemExit("PyYAML is missing from the runner's managed python3 environment")
        try:
            with open(sys.argv[1], encoding="utf-8") as stream:
                manifest = yaml.safe_load(stream)
            apps = manifest["applications"]
            if (type(apps) is not list or len(apps) != 1 or not isinstance(apps[0], dict)
                    or not os.environ["APP_NAME"] or apps[0]["name"] != os.environ["APP_NAME"]
                    or "docker" in apps[0]):
                raise ValueError("invalid or disallowed application manifest")
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
            raise SystemExit("Manifest must contain exactly one non-Docker application named APP_NAME")
        PY
        v="$(cf version)"; echo "$v"; [[ "$v" == *" version 8."* ]]
    - name: Discover current revision
      id: discover
      shell: bash
      env:
        CF_API: ${{ secrets.CF_API }}
        CF_USERNAME: ${{ secrets.CF_USERNAME }}
        CF_PASSWORD: ${{ secrets.CF_PASSWORD }}
        CF_ORG: ${{ vars.CF_ORG }}
        CF_SPACE: ${{ vars.CF_SPACE }}
      run: |
        set -euo pipefail
        umask 077
        export CF_HOME
        CF_HOME="$(mktemp -d "${RUNNER_TEMP%/}/cf-discover.XXXXXX")"
        trap 'rm -rf -- "$CF_HOME"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        cf api "$CF_API"
        cf auth
        cf target -o "$CF_ORG" -s "$CF_SPACE"
        # Parse complete CAPI lists, never localized `cf app` output or its failure as absence.
        read_resource() {
          python3 -I - "$1" "$2" <<'PY'
        import json, sys, uuid
        try:
            with open(sys.argv[1], encoding="utf-8") as stream:
                data = json.load(stream)
            rows, page = data["resources"], data["pagination"]
            if (type(rows) is not list or len(rows) > 1
                    or type(page["total_results"]) is not int
                    or page["total_results"] != len(rows) or page["next"] is not None):
                raise ValueError("incomplete or ambiguous list")
            if sys.argv[2] == "app":
                print(str(uuid.UUID(rows[0]["guid"])) if rows else "")
            else:
                version = rows[0]["version"]
                if type(version) is not int or version < 1 or rows[0]["deployable"] is not True:
                    raise ValueError("no usable deployed revision")
                print(version)
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise SystemExit("Discovery failed: expected a complete app list or one deployable revision")
        PY
        }
        space_guid="$(cf space "$CF_SPACE" --guid)"
        query="$(python3 -I -c 'import os,sys,uuid; from urllib.parse import urlencode; print(urlencode({"names": os.environ["APP_NAME"], "space_guids": str(uuid.UUID(sys.argv[1]))}))' "$space_guid")"
        cf curl "/v3/apps?$query" --fail > "$CF_HOME/apps.json"
        app_guid="$(read_resource "$CF_HOME/apps.json" app)"
        previous_revision=""
        first_deploy=true
        if [[ -n "$app_guid" ]]; then
          cf curl "/v3/apps/$app_guid/revisions/deployed" --fail > "$CF_HOME/revisions.json"
          previous_revision="$(read_resource "$CF_HOME/revisions.json" revision)"
          first_deploy=false
          echo "Prior deployed revision: $previous_revision"
        fi
        printf 'first_deploy=%s\nprevious_revision=%s\n' "$first_deploy" "$previous_revision" >> "$GITHUB_OUTPUT"
    - name: Deploy
      id: deploy
      shell: bash
      env:
        CF_API: ${{ secrets.CF_API }}
        CF_USERNAME: ${{ secrets.CF_USERNAME }}
        CF_PASSWORD: ${{ secrets.CF_PASSWORD }}
        CF_ORG: ${{ vars.CF_ORG }}
        CF_SPACE: ${{ vars.CF_SPACE }}
      run: |
        set -euo pipefail
        umask 077
        export CF_HOME
        CF_HOME="$(mktemp -d "${RUNNER_TEMP%/}/cf-deploy.XXXXXX")"
        trap 'rm -rf -- "$CF_HOME"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        cf api "$CF_API"
        cf auth
        cf target -o "$CF_ORG" -s "$CF_SPACE"
        echo 'push_ready=true' >> "$GITHUB_OUTPUT"
        cf push "$APP_NAME" -f "$RELEASE_DIR/manifest.yml" -p "$RELEASE_DIR/app.zip" --strategy rolling
        cf app "$APP_NAME"
    - name: Verify health
      shell: bash
      env:
        HEALTH_URL: https://<app route>/health/ready  # the service's readiness path
      run: |
        set -euo pipefail
        status="$(curl --disable --fail --silent --show-error --output /dev/null --write-out '%{http_code}' --max-time 10 --retry 5 --retry-delay 5 --retry-max-time 60 "$HEALTH_URL")" && rc=0 || rc=$?
        [[ "$rc" == 0 && "$status" == 200 ]] || { echo "::error::Expected HTTP 200 from readiness endpoint; received ${status:-no response} (curl exit $rc)"; exit 1; }
    - name: Recovery handoff
      if: ${{ (failure() || cancelled()) && steps.deploy.outputs.push_ready == 'true' }}
      shell: bash
      env:
        FIRST_DEPLOY: ${{ steps.discover.outputs.first_deploy }}
        PREVIOUS_REVISION: ${{ steps.discover.outputs.previous_revision }}
      run: |
        echo "::error::Release owner must confirm whether this release reached PCF before retrying or recovering."
        echo "Check the target, active deployment and deployed revision for \"$APP_NAME\"."
        if [[ "$FIRST_DEPLOY" == true ]]; then
          echo "First deploy. If the app was created, use the approved first-deploy recovery plan."
        elif [[ "$FIRST_DEPLOY" == false && "$PREVIOUS_REVISION" =~ ^[1-9][0-9]*$ ]]; then
          echo "Prior revision: $PREVIOUS_REVISION. Verify its droplet is still available."
        else
          echo "Prior state unknown. Reconcile deployment history with the release owner."
        fi
    - name: Dispose release bytes
      if: ${{ always() }}
      shell: bash
      run: rm -rf -- "$RELEASE_DIR"
```

Never cache or upload `CF_HOME`. If forced termination or host loss prevents cleanup, the runner
owner must remove job storage and record evidence before reuse, even for ephemeral runners.

## Verification and rollback handoff

- **Before the push.** Confirm foundation, org, space, and app. Match `APP_NAME` to the manifest
  before authentication. Exclude concurrent deploys during the approved window. Only a successful,
  complete, empty [app lookup](https://v3-apidocs.cloudfoundry.org/#list-apps) establishes a first
  deploy. Require an approved recovery plan for that case. For an existing app, stop unless
  [discovery](https://v3-apidocs.cloudfoundry.org/#list-deployed-revisions-for-an-app) finds exactly
  one deployed revision and it is deployable.
- **After the push.** Digests verify the inputs to `cf push`. [Staging](https://docs.cloudfoundry.org/devguide/push-sub-commands.html)
  creates a new droplet. The example checks for a direct HTTP 200. Keep retries bounded, reject redirects,
  and suppress response bodies. Confirm the deployed revision and use a release identifier or
  correlated telemetry to verify which build served the intended route. Without that evidence,
  mark release identity as unverified.
- **On failure or interruption.** `push_ready` means setup finished. A rollout can outlast the
  job, even if the handoff never runs. Check `cf app`, deployment history and release identity
  before retrying. Consider cancellation only for this release’s active rollout and rollback
  only after confirming the faulty revision is deployed. If state is unclear, stop and reconcile.
  The human release owner follows `pcf-ops` and `production-change-gate` for recovery.

Report the workflow commit, artifact and manifest digests, target, environment, runner group,
verification evidence, recovery commands, and outstanding approvals. Mark untested outcomes
as unverified.
