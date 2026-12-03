import { mergeConfig } from 'vitest/config';
import fixture from './vite.config';

// The status oracle needs stylesheets imported by the rendered App to reach JSDOM.
export default mergeConfig(fixture, { test: { css: true } });
