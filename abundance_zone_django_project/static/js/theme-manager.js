class ApplicationThemeManager {
  constructor() {
    this.storageKey = 'abundance-zone-theme';
    this.media = window.matchMedia('(prefers-color-scheme: dark)');
    this.preference = this.readPreference();
  }

  readPreference() {
    try {
      const saved = window.localStorage.getItem(this.storageKey);
      return ['light', 'dark', 'system'].includes(saved) ? saved : 'light';
    } catch {
      return 'light';
    }
  }

  start() {
    document.querySelectorAll('[data-theme-toggle]').forEach(toggle => {
      toggle.addEventListener('change', () => this.setPreference(toggle.checked ? 'dark' : 'light'));
    });
    document.querySelectorAll('[data-theme-system]').forEach(button => {
      button.addEventListener('click', () => this.setPreference('system'));
    });
    this.media.addEventListener('change', () => {
      if (this.preference === 'system') this.apply();
    });
    window.addEventListener('storage', event => {
      if (event.key === this.storageKey) {
        this.preference = this.readPreference();
        this.apply();
      }
    });
    this.apply();
  }

  setPreference(preference) {
    this.preference = preference;
    try {
      window.localStorage.setItem(this.storageKey, preference);
    } catch {}
    this.apply();
  }

  apply() {
    const dark = this.preference === 'dark' || (this.preference === 'system' && this.media.matches);
    const root = document.documentElement;
    root.dataset.azTheme = dark ? 'dark' : 'light';
    root.classList.toggle('dark', dark);
    root.style.colorScheme = dark ? 'dark' : 'light';
    document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', dark ? 'dark light' : 'light dark');

    document.querySelectorAll('[data-theme-toggle]').forEach(toggle => {
      toggle.checked = dark;
      toggle.setAttribute('aria-checked', String(dark));
    });
    document.querySelectorAll('[data-theme-system]').forEach(button => {
      button.setAttribute('aria-pressed', String(this.preference === 'system'));
    });
    document.querySelectorAll('[data-theme-mode-label]').forEach(label => {
      label.textContent = this.preference === 'system' ? `System · ${dark ? 'Dark' : 'Light'}` : dark ? 'Dark' : 'Light';
    });
    document.querySelectorAll('[data-login-shell]').forEach(shell => {
      shell.dataset.systemTheme = dark ? 'dark' : 'light';
    });
    document.dispatchEvent(new CustomEvent('az:theme-change', { detail: { preference: this.preference, dark } }));
  }
}

document.addEventListener('DOMContentLoaded', () => new ApplicationThemeManager().start());