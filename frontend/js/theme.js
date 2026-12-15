(function () {
  'use strict';
  const key = 'agrodecide.theme';
  const icons = {
    moon: '<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none"><path d="M20.2 15.2A8.5 8.5 0 0 1 8.8 3.8 8.6 8.6 0 1 0 20.2 15.2Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    sun: '<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.5v2m0 15v2m9.5-9.5h-2m-15 0h-2m14.22-6.72-1.42 1.42m-6.56 6.56-1.42 1.42m11.4 0-1.42-1.42m-6.56-6.56L5.9 5.9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>'
  };
  let theme = 'dark';
  try {
    const storedTheme = localStorage.getItem(key);
    if (storedTheme === 'light' || storedTheme === 'dark') theme = storedTheme;
  } catch (error) {}

  function apply() {
    const isDark = theme === 'dark';
    const label = isDark ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro';
    document.documentElement.dataset.agroTheme = theme;
    const button = document.getElementById('agro-theme-toggle');
    if (button) {
      button.innerHTML = isDark ? icons.sun : icons.moon;
      button.setAttribute('aria-label', label);
      button.setAttribute('title', label);
      button.setAttribute('aria-pressed', String(isDark));
    }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = isDark ? '#080a09' : '#244a37';
  }

  apply();
  function mount() {
    let button = document.getElementById('agro-theme-toggle');
    if (!button) {
      button = document.createElement('button');
      button.id = 'agro-theme-toggle';
      button.type = 'button';
      document.body.append(button);
    } else if (button.parentElement !== document.body) {
      document.body.append(button);
    }
    button.addEventListener('click', () => {
      theme = theme === 'dark' ? 'light' : 'dark';
      try {
        localStorage.setItem(key, theme);
      } catch (error) {}
      apply();
    });
    apply();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount, { once: true });
  } else {
    mount();
  }
})();
