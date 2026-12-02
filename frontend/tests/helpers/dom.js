import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { vi } from 'vitest';

const __dirname = dirname(fileURLToPath(import.meta.url));
const originalAddEventListener = window.addEventListener.bind(window);
const trackedListeners = [];

export function cleanupPortal() {
  while (trackedListeners.length > 0) {
    const { type, listener, options } = trackedListeners.pop();
    window.removeEventListener(type, listener, options);
  }
  window.addEventListener = originalAddEventListener;
  localStorage.clear();
  window.location.hash = '';
  document.documentElement.innerHTML = '';
}

export async function mountPortal(portal, initialHash = '') {
  cleanupPortal();
  vi.resetModules();

  const htmlPath = resolve(__dirname, `../../src/${portal}/index.html`);
  const rawHtml = readFileSync(htmlPath, 'utf-8');
  const htmlWithoutModuleScript = rawHtml.replace(
    /<script\s+type="module"\s+src="\.\/app\.js"><\/script>/i,
    ''
  );

  document.documentElement.innerHTML = htmlWithoutModuleScript;
  window.location.hash = initialHash;

  window.addEventListener = (type, listener, options) => {
    trackedListeners.push({ type, listener, options });
    return originalAddEventListener(type, listener, options);
  };

  if (portal === 'client') {
    await import('../../src/client/app.js');
  } else {
    await import('../../src/employee/app.js');
  }
}

export function navigateHash(hash) {
  window.location.hash = hash;
}

export function submitForm(selector) {
  const form = document.querySelector(selector);
  if (!form) {
    throw new Error(`Form not found: ${selector}`);
  }
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
}

export async function waitFor(assertion, timeoutMs = 1500) {
  const start = Date.now();
  let lastError;

  while (Date.now() - start < timeoutMs) {
    try {
      return assertion();
    } catch (err) {
      lastError = err;
      await new Promise((resolvePromise) => setTimeout(resolvePromise, 15));
    }
  }

  throw lastError;
}
