# Browser dependency installation on moving CI images

- Cause: PR #404 run `48652981940` used Ubuntu 26.04 for `ui-contract`.
  Playwright's dependency installer could not obtain the requested Unifont,
  Cyrillic, IPA Gothic, WQY Zen Hei, Loma and FreeFont packages from that
  image's configured repositories. It exited 100 before running a test.
- Fix: pin `ui-contract`, `miniapp-ui` and `dictionary-performance` to
  `ubuntu-24.04`, matching existing PWA browser jobs. All three install the
  same system browser dependencies. Keep the complete install and all tests.
- Risk: this does not change application code or macOS/Windows native jobs.
  Fresh GitHub execution is required to verify Linux installation.
- Prevention: use an explicit supported runner for browser dependency jobs;
  do not remove Chinese/Cyrillic font dependencies or skip UI tests to hide
  an installation failure. Revisit the pin when the new image is verified.

References: [GitHub runner images](https://github.com/actions/runner-images),
[Playwright system requirements](https://playwright.dev/python/docs/intro#system-requirements).
