# Brightspace Integration Research

This document records findings from researching the D2L Brightspace API, its
authentication model, and what access is realistically available to an individual
Purdue student developer.

> **Legend**
> - ✅ Confirmed from official documentation
> - ⚠️ Inferred from documentation + community evidence — treat as likely but not guaranteed without direct Purdue IT confirmation
> - ❌ Blocked or unavailable

---

## 1. Brightspace API overview

The Brightspace Learning Platform (LP) exposes a REST API sometimes called the
**Valence API**.  Endpoints follow the pattern:

```
GET https://<institution>.brightspace.com/d2l/api/lp/<version>/<resource>/
```

For Purdue, the base URL is **`https://purdue.brightspace.com`** ✅ (confirmed
live; unauthenticated requests receive an HTTP 302 redirect to the login page).

Official API reference: <https://docs.valence.desire2learn.com/>

---

## 2. Authentication

### Two supported methods ✅

**OAuth 2.0 Authorization Code Grant** (user-delegated access)
- The application redirects the user to `https://auth.brightspace.com/oauth2/auth`.
- After the user logs in and consents, Brightspace redirects back with an
  authorization code that the app exchanges for an access + refresh token pair.
- Access tokens are bearer tokens sent in the HTTP `Authorization: Bearer <token>` header.
- Token endpoint: `https://auth.brightspace.com/core/connect/token`
- This is the appropriate model for a personal tool acting on behalf of a single
  student.

**OAuth 2.0 Client Credentials Grant** (server-to-server)
- Uses a JWT client assertion signed with a private key to obtain a token.
- The token acts as a service user (a non-human account), not a real person.
- Requires a Brightspace-registered service user, which only an admin can create.
- Not appropriate for a personal student project.

Sources:
- <https://docs.valence.desire2learn.com/basic/oauth2.html>
- <https://community.d2l.com/brightspace/kb/articles/33526-register-an-oauth2-0-application-for-server-to-server-authentication>

---

## 3. The registration blocker — the core obstacle

### What registration requires ✅

Before any OAuth flow can begin, an application must be **registered** in the
institution's Brightspace instance.  Registration happens through the
**Manage Extensibility** admin tool.  The steps are:

1. Log in to Brightspace as a user with the **Manage Extensibility** permission.
2. Go to Manage Extensibility → OAuth 2.0 → Register an app.
3. Choose the grant type, provide a redirect URI, declare OAuth scopes, and
   set a token lifetime.
4. Brightspace issues a `client_id` and `client_secret`.

The **Manage Extensibility** permission is an administrative role.  Regular
Purdue students do not have this permission. ⚠️

Sources:
- <https://docs.valence.desire2learn.com/basic/oauth2.html#application-registration-procedure>
- <https://ed.link/docs/schools/connect/brightspace> ("You must be a Brightspace
  Administrator to complete the integration process.")
- <https://cloudchat.cloudhumans.com/hc/claudia-agentica/articles/1793575889-how-to-connect-d2_l-brightspace-to-claud_ia>
  ("You will need a Brightspace administrator with access to the Manage Extensibility tool.")

### What this means for this project ❌

**Individual Purdue students cannot self-register an OAuth application.**
Getting a `client_id` requires asking Purdue IT (Teaching and Learning
Technologies, `tlt@purdue.edu`) to register the app on our behalf — and that
approval is not guaranteed.

This is not a limitation of the OAuth spec; it is an institutional policy
choice that Purdue (like most universities) makes to control third-party access
to their LMS.

---

## 4. Relevant API endpoints

If access is ever granted, these are the endpoints needed for the existing tools:

| Tool | Endpoint | Required scope |
|---|---|---|
| `get_enrolled_courses` | `GET /d2l/api/lp/1.49+/enrollments/myenrollments/` | `enrollment:own_enrollment:read` |
| `get_course_details` | `GET /d2l/api/lp/1.49+/enrollments/myenrollments/{orgUnitId}` | `enrollment:own_enrollment:read` |
| `get_courses_by_semester` | `GET /d2l/api/lp/1.49+/enrollments/myenrollments/?startDateTime=...&endDateTime=...` | `enrollment:own_enrollment:read` |

The `myenrollments` endpoint returns a paged `MyOrgUnitInfo` block per
enrolled org unit.  The `orgUnitTypeId` query parameter can be used to filter
to course offerings specifically (org unit type 3).

Sources:
- <https://docs.valence.desire2learn.com/res/enroll.html>
- <https://readyedu.atlassian.net/wiki/spaces/CGSD/pages/1342865410/LMS+-+D2L+Brightspace+OAuth>

---

## 5. What about Purdue's Duo 2FA?

Purdue uses **Duo Security** for two-factor authentication on all Brightspace
logins.  Even if an OAuth app were registered, the Authorization Code Grant
flow would require the user to complete Duo 2FA interactively in a browser
before the redirect back to the application.

This is compatible with a standard browser-redirect OAuth flow: the user opens
a URL, logs in through Purdue's SSO, approves the Duo push, and is redirected
back.  It is not an obstacle to OAuth itself, but it means the token acquisition
step cannot be fully automated — the user must interact with Duo at least once
per token lifetime.

---

## 6. Alternatives if official API access remains unavailable

### Option A — Request access from Purdue IT ⚠️ (recommended first step)

Contact `tlt@purdue.edu` or submit a request through the Purdue IT service
portal at <https://service.purdue.edu/TDClient/32/Purdue/Requests/Service/44/Learning-Management>.
Explain the use case (personal tool, read-only, own data only).  Approval
probability is unknown and there is no documented self-service path for students.

### Option B — Playwright browser automation ⚠️ (viable, unofficial)

A parallel Purdue student project,
[brightspace-mcp-server](https://github.com/pranav-vijayananth/brightspace-mcp-server),
uses Playwright to automate a real browser session through Purdue's SSO and Duo 2FA,
then scrapes the Brightspace web interface.

Characteristics:
- Does not require IT approval.
- Uses real credentials stored in `.env` (security concern if mishandled).
- Requires the user to approve a Duo push each session (or use a persistent
  browser session).
- Fragile: breaks if Brightspace changes its HTML structure or login flow.
- Personal-use only; would likely violate Purdue's Terms of Use if used to
  access data for other users.

This project explicitly defers browser automation to a later phase and will not
implement it now.

### Option C — Export and import ⚠️ (manual, limited)

Brightspace allows users to export some data (grades, calendar) manually
through the web interface.  This would not support real-time queries but could
serve as a one-time data import for testing.

---

## 7. Architecture impact

The current architecture already anticipates this limitation.  The `data_provider.py`
module is the only place that knows where data comes from.  The `brightspace_client.py`
HTTP client being introduced in Phase 4 is wired into the config and HTTP layer
but is **not** connected to any MCP tools yet.  The progression will be:

```
Phase 4 (now):  config + HTTP client skeleton, offline tests with mocks
Phase 5+:       IF registration is obtained → wire client into data_provider
                IF browser automation is chosen → Playwright provider
```

No MCP tools, no data models, and no test fixtures need to change when the
data source is eventually swapped.

---

## 8. Summary

| Question | Finding |
|---|---|
| How does Brightspace API auth work? | OAuth 2.0 Authorization Code Grant (user-delegated) or Client Credentials Grant (service user). Bearer token in `Authorization` header. |
| Does OAuth app registration require admin approval? | ✅ Yes — only a Brightspace admin with Manage Extensibility access can register an app. |
| Can a Purdue student self-register? | ❌ No — students do not have this permission. Must request from Purdue IT. |
| What scopes are needed for course retrieval? | `enrollment:own_enrollment:read` |
| Which endpoint retrieves enrolled courses? | `GET /d2l/api/lp/1.49+/enrollments/myenrollments/` |
| What alternatives exist? | (1) Request IT registration, (2) Playwright browser automation, (3) Manual export. |
| What is the recommended next step? | Attempt to register through Purdue IT (`tlt@purdue.edu`). |
