# Unreleased

- Original frames in **Prefer Bluetooth** mode now receive the download request over Bluetooth instead of through SwitchBot's cloud, so new pictures no longer depend on the cloud reaching the frame. The frame still downloads over its own Wi-Fi. Progress is read from the frame, and delivery is confirmed from its stored pictures.
- Tolerate Bluetooth dropping during the download, retry once only when the download never started, and report the frame's own state on failure. Sending the same picture again selects it without another download if it has already arrived.
- Register an original-frame picture again if it was deleted from the SwitchBot album, instead of repeatedly asking the frame for an id that no longer exists.
- Accept an original-frame picture list containing an empty or repeated entry.
- The cloud request is still used when Bluetooth is unreachable and in Wi-Fi-only mode. Frame 2 delivery is unchanged.

# 0.7.4-beta.1 — 24 December 2026

- Give frame-status checks up to 65 seconds instead of 20 in the optional upload-first library for the original 31.5-inch Wi-Fi frame. Allow up to three attempts for temporary readiness failures.
- Add **Retry saved picture** for a verified saved source, a prepared picture awaiting its first registration, or an existing delivery whose album entry still matches. An uncertain registration is never repeated automatically.
- Keep previous-picture cleanup separate and wait for reported storage and selection before removing an eligible previous picture. Frame 2 Bluetooth delivery is unchanged.
- After updating, restart Home Assistant and refresh the dashboard to load the new card.

# 0.7.3-beta.1 — 22 December 2026

- Fix bin reminders missed when holiday changes move collection eve away from the configured weekday. Actual blue/black collection dates now control reminders on any weekday; the chosen weekday retains no-collection artwork.
- Refresh schedules every six hours, at startup when stale, and again at the 16:00 display window; retain 19:30 restoration and restart-safe cleanup.
- Corroborate Erewash Christmas calendar dates against the official notice without double-shifting already adjusted dates. Missing or conflicting data raises a persistent HA warning and uses bounded retries.
- Preserve user calendar sources, private configuration, enabled switches, and frame transfer behavior. The optional companion folder needs a manual update alongside HACS.

# 0.7.2-beta.1 — 20 November 2026

- Optional original 31.5-inch Wi-Fi library sends now save the source and return pending before image preparation, registration and delivery waits. A bounded background worker resumes after restart and retries the same registration without creating another album entry.
- Persist command intent, identity and attempt budgets; verify storage before selection and confirmation before previous-picture cleanup. Uncertain registration stops for reconciliation.
- Animated send progress bar; completed green bar/check only for confirmed device storage and selection. Errors stay readable, with previous-picture cleanup separate.
- Historical generic controller failures appear in collapsed, timestamped diagnostics instead of looking like new errors when opening the dashboard. Current action/delivery errors remain visible.
- Collapsed private gallery with full-resolution download, recoverable trash and undo. Preserve optional bin-reminder on/off controls and bundled bin artwork import.
- Clarify advanced mounting calibration; preserve multi-frame setup, regions, bin reminders and existing Frame 2 Bluetooth behavior.
- No automatic first-run collection purge. Original-frame Wi-Fi transfer still requires SwitchBot cloud. This remains a beta.

# 0.7.1-beta.1 — 18 November 2026

- Optional upload-first private library for original 31.5-inch frames in Wi-Fi mode. Back up the cloud originals, upload and confirm/select the new artwork, then archive/remove only the eligible previous picture in the background.
- Persist each cleanup independently; an older deletion timeout no longer blocks new sends when device and cloud capacity remain available.
- Reconcile already-absent pictures after restart without issuing another deletion. Release the frame lock between cleanup polls.
- Keep current selection, notification/restore references and verified private gallery originals protected. No automatic first-run purge or migration is enabled.
- Preserve public multi-frame onboarding, account regions, local Frame 2 behaviour and optional bin reminders.

# 0.7.0-beta.1

- Private HA artwork gallery: save uploads/generated art, select previews and send to any configured destination; automation action included.
- Optional bin fan artwork, imported only on request.
- Optional original 31.5-inch Wi-Fi bin reminder: user-supplied calendar or Erewash UPRN, reminder weekday, 16:00 display and 19:30 restore/purge.
- Persist restoration intent across restarts; verify device-local notification removal before clearing it.
- Original-frame cache release/download checks, bounded retry and diagnostic stages; stored-picture Sync avoids altering static schedules.
- Retain public multi-frame routing, account-region handling and Frame 2 local controls.

# Changelog

## 0.6.0-beta.1 — 9 November 2026

First public beta, packaged independently from the development installation.

- Guided app-account sign-in, frame discovery and per-frame connection setup.
- Optional discard of cloud credentials after obtaining a local Bluetooth key.
- Multiple frame entries with isolated image tracking and explicit routing.
- Bundled dashboard for upload, generation preview, orientation, connection mode and confirmed oldest-picture replacement.
- Authenticated large-source preparation and private replaced-picture backups.
- Existing tested Frame2 local transport and original-frame cloud transport profiles, including improved31.5-inch colour conversion.
- Optional notification switch and opt-in example picture; retained local notification copy excluded from normal rotation.
- Own-account optional Cloudflare configuration.
- Synthetic tests, isolated Home Assistant API smoke tests, public-file checks and release hash manifest.

This beta does not claim every firmware, region, proxy or Frame2 size is supported. See README and docs/VALIDATION.md before installing.
