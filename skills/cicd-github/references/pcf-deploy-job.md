# PCF deployment job

For PCF deployment-job authoring. `SKILL.md` owns authority; load `stack-profile` before runner,
infrastructure, runtime or identity recommendations.

## Contents

- [Preconditions and design](#preconditions-and-design)
- [Planning skeleton](#planning-skeleton)
- [Verification and rollback handoff](#verification-and-rollback-handoff)

## Preconditions and design

- An owner-confirmed runner group with foundation access, selected by group and labels; labels
  alone do not restrict the eligible group. Supply checksum-verified pinned cf CLI v8 and approved
  pinned `python3` with pinned PyYAML in its managed environment. `python3 -I` ignores user-site
  packages and `PYTHONPATH`; discovery itself uses only stdlib.
- A GitHub environment whose required reviewers and environment-scoped credentials for a
  least-privilege PCF service account are configured on this repository.
  Naming the environment in YAML does not establish that protection.
- A deployment-branch rule on that environment limiting deploys to the reviewed branch or tags,
  verified in the repository settings. GitHub's default is no restriction, so without the rule and
  the job's `if:` guard a pull-request run can deploy unmerged code with production credentials.
- A trusted `build` job (followed by lower-environment verification of that exact artifact) that
  uploads `app-build` with `app.zip` and a reviewed single-app `manifest.yml`, and exposes their
  SHA-256 digests as `app_sha256` and `manifest_sha256` outputs. Production promotes those exact
  tested bytes behind the `production` environment's required reviewers (if using a separate
  `workflow_dispatch` deploy workflow instead, download and verify an immutable, attested release
  artifact by pinned tag/digest rather than rebuilding a moving branch). The manifest must be
  self-contained, without credentials or a Docker-image deployment path.
- Shell tracing off. `cf auth` with no arguments reads `CF_USERNAME` and `CF_PASSWORD` from the
  environment; never put them in argv.
- Health checks, rollback commands, and the release-readiness and exact human approval evidence
  required by the existing production-change process. Preparing this evidence grants no approval.

## Planning skeleton

Follow the repository's action-version policy; absent one, pin reviewed full commit SHAs as shown.
The general skill does not impose the PCF example's identity choices on other workflows.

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
      if: ${{ (failure() || cancelled()) && steps.deploy.outcome != 'skipped' }}
      shell: bash
      env:
        FIRST_DEPLOY: ${{ steps.discover.outputs.first_deploy }}
        PREVIOUS_REVISION: ${{ steps.discover.outputs.previous_revision }}
      run: |
        echo "::error::Deploy or health check did not succeed. The release owner chooses the recovery:"
        echo "Check live state first: cf app \"$APP_NAME\""
        if [[ "$FIRST_DEPLOY" == true ]]; then
          echo "First deploy: no previous revision exists; inspect the app and use the approved first-deploy recovery plan."
        elif [[ "$FIRST_DEPLOY" == false && "$PREVIOUS_REVISION" =~ ^[1-9][0-9]*$ ]]; then
          echo "rollout still running: cf cancel-deployment \"$APP_NAME\""
          echo "rollout finished: cf rollback \"$APP_NAME\" --version $PREVIOUS_REVISION"
        else
          echo "Discovery incomplete or outputs unavailable: inspect the job and app state before choosing recovery."
        fi
    - name: Dispose release bytes
      if: ${{ always() }}
      shell: bash
      run: rm -rf -- "$RELEASE_DIR"
```

This is a planning example; the human release owner owns deployment execution.
`--strategy rolling` serves old and new instances at the same route during the rollout; use it only
when they are compatible. Otherwise the human release owner plans blue-green with
`pcf-ops`. Neither path undoes data migrations or external effects.
The private `CF_HOME` contains tokens. Never cache/upload it. The runner owner must remove job
storage after forced termination or host loss, when shell traps cannot run; ephemeral registration
alone does not erase the filesystem. Record that cleanup evidence before runner reuse.

## Verification and rollback handoff

Keep explicit health checks and nonexecuting recovery advice, as in `Verify health`/`Recovery handoff`.
Before credentials, bind the sole manifest app to `APP_NAME`; use that identity in discovery,
[push](https://cli.cloudfoundry.org/en-US/v8/push.html), inspection and recovery. Adapt readiness URL/
success contract (including content when needed). This example requires direct HTTP 200, rejects
redirects, suppresses bodies and annotates curl failures. Retries are count/time-bounded:
`Retry-After` overrides `--retry-delay`, so retain `--retry-max-time`. First-argument `--disable`
prevents runner curl config changing behavior; `--fail` alone accepts redirects. See
[curl options](https://curl.se/docs/manpage.html).
A successful, complete empty app list establishes a first deploy; lookup errors,
malformed responses, multiple apps, or missing/non-deployable/multiple current revisions stop
before `cf push`. First-deploy approval must include recovery without revision rollback (for example,
the release owner's approved stop/isolation of the newly created app and routes); the job never
invents a prior revision. Scope the list to the targeted space and URL-encode the name.
The [CAPI app list](https://v3-apidocs.cloudfoundry.org/#list-apps) and
[deployed-revision list](https://v3-apidocs.cloudfoundry.org/#list-deployed-revisions-for-an-app)
supply the machine contract; [cf CLI v8 curl](https://cli.cloudfoundry.org/en-US/v8/curl.html)
provides `--fail` for HTTP errors. This is an observation before the push, not a remote lock;
exclude concurrent deployments to this app through other jobs or humans during the approved window.
The published cf CLI v8 command pages describe 8.0.0 and omit later behavior: read `cf help
<command>` on the runner's pinned CLI. Current v8 `cf push` and `cf rollback` also accept
`--strategy canary` with `--max-in-flight` and `--instance-steps`.
`cf rollback <app> --version <n>` requires the version and prompts unless `-f`.
`cf cancel-deployment <app>` resets the droplet but not environment-variable or binding changes, and
does not guarantee zero downtime. Revision retention limits the rollback; see
`pcf-ops`. A job timeout or cancellation during `cf push` likely leaves the
platform rollout running, so check `cf app` before choosing. Static validation
cannot prove foundation reachability, credential validity, application health, or rollback success;
treat those as unverified until the human-approved run produces evidence. Report the workflow and
artifact SHA, PCF API/org/space identifiers without credentials, environment, runner group,
manifest, verification commands, rollback commands, and the approval still required.
