#!/usr/bin/env node
/* Maya AI browser driver (local only).
 *
 * Reads a JSON job {url, fields, clicks, submit, screenshot, headless,
 * keep_open, browser, timeout_ms, wait_ms, profile_dir} and writes a JSON
 * result {ok, url, title, filled, clicked, screenshot, error}.
 *
 * Uses Playwright-core with installed Microsoft Edge / Google Chrome.
 * No browser download is required when Edge or Chrome is installed.
 */
'use strict';

const fs = require('fs');
const readline = require('readline');

const INSTALL_HINT =
  'Playwright is not installed. Run: npm install --prefix ' +
  '"JARVIS/custom/tools/browser_driver" (Maya uses installed Microsoft ' +
  'Edge / Google Chrome; no browser download needed).';

function writeResult(resultPath, result) {
  try {
    fs.writeFileSync(resultPath, JSON.stringify(result), 'utf8');
  } catch (err) {
    process.stderr.write(`Could not write browser result: ${err.message}\n`);
  }
}

function cssAttr(name, value) {
  const escaped = String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"');
  return `[${name}="${escaped}"]`;
}

function explicitFactories(page, text) {
  const lowered = text.toLowerCase();
  const prefixes = [
    ['css=', (rest) => page.locator(rest)],
    ['xpath=', (rest) => page.locator('xpath=' + rest)],
    ['label=', (rest) => page.getByLabel(rest, { exact: false })],
    ['placeholder=', (rest) => page.getByPlaceholder(rest, { exact: false })],
    ['name=', (rest) => page.locator(cssAttr('name', rest))],
    ['id=', (rest) => page.locator(cssAttr('id', rest))],
    ['aria-label=', (rest) => page.locator(cssAttr('aria-label', rest))],
    ['text=', (rest) => page.getByText(rest, { exact: false })],
    ['testid=', (rest) => page.getByTestId(rest)],
    ['role=', (rest) => page.locator(rest)],
  ];
  for (const [prefix, builder] of prefixes) {
    if (lowered.startsWith(prefix)) {
      const rest = text.slice(prefix.length).trim();
      if (!rest) return [];
      return [() => builder(rest)];
    }
  }
  return null;
}

async function firstExisting(factories) {
  for (const factory of factories) {
    let locator;
    try {
      locator = factory();
      const count = await locator.count();
      if (count > 0) {
        for (let index = 0; index < Math.min(count, 8); index++) {
          const candidate = locator.nth(index);
          try {
            if (await candidate.isVisible()) return candidate;
          } catch (err) {
            /* try next visible candidate */
          }
        }
        return locator.first();
      }
    } catch (err) {
      /* try next locator strategy */
    }
  }
  return null;
}

async function fieldLocator(page, target) {
  const text = String(target).trim();
  const explicit = explicitFactories(page, text);
  if (explicit !== null) return firstExisting(explicit);
  return firstExisting([
    () => page.getByLabel(text, { exact: false }),
    () => page.getByPlaceholder(text, { exact: false }),
    () => page.locator(cssAttr('name', text)),
    () => page.locator(cssAttr('id', text)),
    () => page.locator(cssAttr('aria-label', text)),
    () => page.locator(text),
  ]);
}

async function clickLocator(page, target) {
  const text = String(target).trim();
  const explicit = explicitFactories(page, text);
  if (explicit !== null) return firstExisting(explicit);
  return firstExisting([
    () => page.getByRole('button', { name: text, exact: false }),
    () => page.getByRole('link', { name: text, exact: false }),
    () => page.getByRole('menuitem', { name: text, exact: false }),
    () => page.getByRole('tab', { name: text, exact: false }),
    () => page.getByRole('checkbox', { name: text, exact: false }),
    () => page.getByRole('radio', { name: text, exact: false }),
    () => page.getByText(text, { exact: true }),
    () => page.getByText(text, { exact: false }),
    () => page.locator(text),
  ]);
}

async function submitLocator(page) {
  return firstExisting([
    () => page.locator('button[type="submit"], input[type="submit"]'),
    () => page.locator('button:has-text("Submit")'),
    () => page.locator('input[type="button"][value="Submit"]'),
    () => page.getByRole('button', { name: 'Submit', exact: false }),
  ]);
}

async function applyField(locator, value) {
  const text = String(value);
  const tag = String(await locator.evaluate((el) => el.tagName.toLowerCase())).toLowerCase();
  const inputType = String((await locator.getAttribute('type')) || '').toLowerCase();
  if (tag === 'select') {
    try {
      await locator.selectOption({ label: text });
    } catch (err) {
      await locator.selectOption(text);
    }
    return 'selected';
  }
  if (tag === 'input' && (inputType === 'checkbox' || inputType === 'radio')) {
    const checked = ['1', 'true', 'yes', 'on', 'checked'].includes(text.trim().toLowerCase());
    if (checked) {
      await locator.check();
      return 'checked';
    }
    await locator.uncheck();
    return 'unchecked';
  }
  if (tag === 'input' && inputType === 'file') {
    await locator.setInputFiles(text);
    return 'file set';
  }
  await locator.fill(text);
  return 'filled';
}

async function settle(page, timeoutMs) {
  await page
    .waitForLoadState('domcontentloaded', { timeout: Math.min(timeoutMs, 10000) })
    .catch(() => {});
}

async function launchBrowser(chromium, browserChoice, headless, profilePath) {
  const choice = String(browserChoice || 'auto').trim().toLowerCase();
  let channels;
  if (choice === 'auto' || choice === '') {
    channels = ['msedge', 'chrome', null];
  } else if (choice === 'edge' || choice === 'msedge') {
    channels = ['msedge'];
  } else if (choice === 'chrome') {
    channels = ['chrome'];
  } else if (choice === 'chromium') {
    channels = [null];
  } else {
    throw new Error(`Unknown browser '${browserChoice}' (use auto, edge, chrome or chromium).`);
  }

  const errors = [];
  for (const channel of channels) {
    const options = { headless };
    if (channel) options.channel = channel;
    try {
      if (profilePath) {
        const context = await chromium.launchPersistentContext(profilePath, options);
        return { browserLike: context, isContext: true };
      }
      const browser = await chromium.launch(options);
      return { browserLike: browser, isContext: false };
    } catch (err) {
      let detail = String((err && err.message) || err).trim().replace(/\s+/g, ' ');
      if (detail.length > 220) detail = detail.slice(0, 220) + '...';
      errors.push(`${channel || 'chromium'}: ${detail}`);
    }
  }
  throw new Error(
    'Could not start Edge, Chrome or Playwright Chromium. ' +
      'Install Edge/Chrome or run `npx playwright install chromium`. Details: ' +
      errors.join('; ')
  );
}

function waitForEnter() {
  return new Promise((resolve) => {
    const rl = readline.createInterface({ input: process.stdin });
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      try {
        rl.close();
      } catch (err) {
        /* ignore */
      }
      resolve();
    };
    rl.once('line', finish);
    rl.once('close', finish);
  });
}

async function runJob(job, result) {
  let chromium;
  try {
    ({ chromium } = require('playwright-core'));
  } catch (err) {
    result.error = INSTALL_HINT;
    return;
  }
  if (!Number.isFinite(job.timeout_ms) || job.timeout_ms <= 0) {
    result.error = 'timeout_ms must be greater than zero.';
    return;
  }
  if (!Number.isFinite(job.wait_ms) || job.wait_ms < 0) {
    result.error = 'wait_ms cannot be negative.';
    return;
  }

  const timeoutMs = Math.trunc(job.timeout_ms);
  const waitMs = Math.trunc(job.wait_ms);
  let session = null;
  try {
    session = await launchBrowser(chromium, job.browser, !!job.headless, job.profile_dir || null);
    const browserLike = session.browserLike;
    const page = session.isContext
      ? browserLike.pages()[0] || (await browserLike.newPage())
      : await browserLike.newPage();
    page.setDefaultTimeout(timeoutMs);

    await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: timeoutMs });
    await page.waitForLoadState('load', { timeout: Math.min(timeoutMs, 10000) }).catch(() => {});

    for (const [target, value] of job.fields || []) {
      const locator = await fieldLocator(page, target);
      if (!locator) {
        throw new Error(
          `Field not found: '${target}'. Use a label, placeholder, name/id or a css=/xpath= selector.`
        );
      }
      const status = await applyField(locator, String(value));
      result.filled.push({ target, status });
    }

    for (const target of job.clicks || []) {
      const locator = await clickLocator(page, target);
      if (!locator) throw new Error(`Click target not found: '${target}'`);
      await locator.click();
      result.clicked.push(target);
      await settle(page, timeoutMs);
    }

    if (job.submit) {
      const locator = await submitLocator(page);
      if (!locator) {
        throw new Error('Submit button not found (use --click with a selector instead).');
      }
      await locator.click();
      result.clicked.push('submit');
      await settle(page, timeoutMs);
    }

    if (waitMs > 0) await page.waitForTimeout(waitMs);

    if (job.screenshot) {
      await page.screenshot({ path: job.screenshot, fullPage: true });
      result.screenshot = job.screenshot;
    }

    result.url = page.url();
    result.title = await page.title();
    result.ok = true;

    if (job.keep_open && !job.headless) {
      process.stdout.write('Form ready. Press Enter to close the browser window...\n');
      await waitForEnter();
    }
  } finally {
    if (session && session.browserLike) {
      try {
        await session.browserLike.close();
      } catch (err) {
        /* ignore close errors */
      }
    }
  }
}

async function main() {
  const jobPath = process.argv[2];
  const resultPath = process.argv[3];
  const result = {
    ok: false,
    url: '',
    title: '',
    filled: [],
    clicked: [],
    screenshot: '',
    error: '',
  };
  if (!jobPath || !resultPath) {
    process.stderr.write('Usage: node driver.js <job.json> <result.json>\n');
    process.exitCode = 2;
    return;
  }
  let job;
  try {
    job = JSON.parse(fs.readFileSync(jobPath, 'utf8'));
  } catch (err) {
    result.error = `Invalid browser job: ${err.message}`;
    writeResult(resultPath, result);
    return;
  }
  result.url = job.url || '';
  try {
    await runJob(job, result);
  } catch (err) {
    result.ok = false;
    result.error = String((err && err.message) || err).trim() || 'Browser action failed';
  }
  writeResult(resultPath, result);
}

main();
