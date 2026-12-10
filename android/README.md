# AI Agents HQ — Android client

Native Android application using Kotlin, Jetpack Compose and Material 3.

## Current scope
- First-run owner bootstrap using the server-provided one-time `X-Bootstrap-Secret`, followed by owner sign-in against the FastAPI cookie-session API.
- Bootstrap secret is entered at runtime only, cleared when setup mode is exited, and never written to preferences or logs.
- API redirects are disabled so session cookies and bootstrap headers cannot be forwarded to another host.
- Create and cancel owner-assigned tasks from the mobile task queue.
- In-memory cookie handling and CSRF header propagation for state-changing requests.
- API response bodies are limited to 1 MiB before UTF-8 decoding to prevent unexpectedly large responses from consuming unbounded memory; the size-limit reader has dedicated unit tests.
- Dashboard summary, 108-role registry view, task list and owner sign-out.
- Owner Security screen to create/revoke exact permission grants, issue short-lived approvals (1–30 minutes), and review recent audit events.
- Local sign-out always clears the in-memory session cookie, even when the backend cannot be reached; the UI reports when server-side revocation could not be confirmed.
- Owner Knowledge tab to search/review active records and create records with public/internal/confidential sensitivity.
- Knowledge search is bounded to 100 records per request; owner access may view confidential active records.
- The sign-in screen includes an unauthenticated `/health` connection check. A successful result confirms API reachability only; it does not authenticate the owner or verify protected endpoints.
- Backend URL can be entered and tested with the unauthenticated `/health` endpoint on the sign-in screen. Hosted backends must use HTTPS. On first setup, enter the bootstrap secret configured by the server operator as `AIHQ_BOOTSTRAP_SECRET`; the app does not generate or store this server secret.
- Sign-in and first-run setup screens scroll and account for the on-screen keyboard on smaller phones.
- No password or agent credential is persisted by the client.

## Build
Requirements: Android SDK 35 and JDK 17. From this directory:

```bash
gradle assembleDebug
```

The GitHub Actions Android workflow runs this debug build when files under `android/**` or the workflow itself change on `phase-1-foundation`. A successful run uploads `ai-agents-hq-debug-apk`. CI success proves compilation and packaging only; it does not replace installation, sign-in or physical-device testing.

The debug manifest permits HTTP only to support local development. The release manifest blocks cleartext HTTP. For a physical phone, use a publicly reachable HTTPS backend URL; emulator-only `http://10.0.2.2:8000` works in debug builds.

## Current limitations
This is the first Android client foundation, not a production APK release. Detailed agent controls, secure credential storage, offline handling, app icon, release signing and device testing remain future work. Knowledge archiving is currently available through the backend owner API, not the Android screen. Do not put production secrets in the app.
