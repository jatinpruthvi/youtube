# The YouTube credential: how it stays alive, and what happens when it does not

> **The short answer.** The architecture had one unexamined assumption — that a refresh token stays valid forever because it has no
> expiry date in it. It does have a clock, and the clock is set by a **console setting, not by the token**: a client in `Testing` is
> issued a token that dies in **seven days**.
>
> The best fix is not a setting but the **project's user type**. The current console offers **Personal** mode, which is exempt from
> verification, from the 100-user cap and from the seven-day expiry — and it is a **one-time choice that cannot be entered later**.
> Since this project has no Google Cloud project yet, that choice is available exactly once, now. Made correctly, `G1` stops being a
> risk that has to be monitored and becomes a property that cannot silently regress.
>
> If the project already exists as `External`, the fallback is `In production` **unverified**, which also stops the timer — but it can be
> switched back, it demands a homepage and a privacy-policy URL before the button even enables, and it shows a warning at consent. So:
> **decide the user type before creating anything** (`D-22`); assert at mint; canary daily; never let code re-consent.
>
> Every claim below was checked on **2026-11-24** against Google's own documentation and against two independent 2026 write-ups that
> report observed token responses. Where the evidence is a third party's observation rather than Google's statement, it says so.

## 1. The facts that decide it

| Fact | Evidence | Consequence here |
| :--- | :--- | :--- |
| A client with consent screen in **`Testing`** is issued a refresh token **expiring in 7 days** (`refresh_token_expires_in: 604800`) | Google identity docs, updated **2026-11-19** | the current plan's stored token dies weekly, silently |
| **`Personal`** user type: *"not subject to the OAuth user cap or 7-day test user token expiration, and do not display the unverified app screen"* | Google Cloud help, *App audience* | **the best option**, if chosen at project creation |
| `Personal` *"is a one-time selection… cannot be changed to External or Internal, and existing External or Internal applications cannot be switched to Personal"* | same page | **the choice is irreversible** — it must be made before the project exists |
| `Personal` authorises **only the account that created it** (`client_user_mismatch` otherwise) | same page | exactly this operator and this channel; a blocker only if a second person ever needs access |
| Publishing an `External` app to **`In production`** stops the 7-day clock **even while unverified** | observed token responses, two independent 2026 write-ups; a YouTube-specific setup confirmed the same | the fallback, not the first choice |
| The **Publish app** button stays disabled until *"valid app name, support email, homepage url, and privacy policy url"* exist | an observed console session, **2026-11-08** | the fallback costs a domain page, not just a click |
| **OOB** copy/paste flow blocked **Jan 2023**; desktop clients must use **loopback + PKCE** | Google OOB migration guide | the mint procedure is a loopback redirect, not `oob` |
| **100 refresh tokens per account per client ID**; minting the 101st silently kills the oldest | Google identity docs | never let code re-consent; a re-auth loop destroys the working token |
| A token unused for **six months** is revoked | Google identity docs | a daily refresh canary satisfies this for free |
| Revoking one grant killed **both** live grants in an observed test | third-party spike, **2026-11-08** | the runbook must never call `/revoke` to rotate |

## 2. The decision — `D-22`

> **D-22** — the Google Cloud project is created in **`Personal` mode**. If it already exists as `External`, it is published to
> `In production` and stays **unverified** (single operator, ≤100 users, warning accepted). A `Testing`-status client is never used for
> the pipeline. The choice is made before `INF-03` creates anything, because `Personal` cannot be entered later.

| Option | 7-day expiry | Verification | Can be set later? | Verdict |
| :--- | :---: | :---: | :---: | :--- |
| `External` + `Testing` | **yes** | none | yes | **forbidden** — the token dies weekly |
| `External` + `In production`, unverified | no | none (warning screen) | yes, and reversible | fallback for an existing project |
| `Personal` user type | **no** | none | **no — one-time** | **adopted** (`D-22`) |
| Service account + domain-wide delegation | — | — | — | impossible: consumer channels have no Workspace domain to delegate from |

**Why "Personal" beats "publish to production" even though both work.** Publishing to production is a *setting*: a re-consent done in a
hurry, a console experiment, or a project imported from a template can put it back to `Testing`, and the only symptom is a token that
dies a week later. The user type is a *property of the project* — there is no `Testing` state to fall back into, no warning screen to
click through, and no expiry field to watch. `D-22` prefers the fix that cannot regress, and pays for it with a one-way door that costs
nothing in a single-operator business.

## 3. What must happen before the project exists

1. **Decide the user type first.** Personal mode is created in one step from the Auth Platform onboarding page; there is no upgrade
   path from `External` afterwards, short of a new project (and a new OAuth client, and a new consent — which is survivable, but is a
   second ten-minute runbook run).
2. **If the project already exists as `External`**, do not publish blindly: the button needs a homepage URL and a privacy-policy URL.
   The channel's domain (`ARCHITECTURE.md` §4) and its privacy page satisfy this, and a privacy policy is required for the channel
   anyway.
3. **Enable only what is used:** YouTube Data API v3, and the YouTube Analytics API (`Module 9`'s collector). Scopes: `youtube.upload`
   and `youtube.readonly`/`yt-analytics.readonly`. Nothing else — an unused sensitive scope is a verification obligation with no benefit.

## 4. The mint procedure — headless, once, ten minutes

The control plane has no browser, and the loopback redirect must reach one. Three ways, in order of preference:

| Route | How it works | When to use it |
| :--- | :--- | :--- |
| **Paste-the-URL-back** | the server prints the consent URL with `state` + PKCE; the operator approves on any browser; the browser lands on `http://127.0.0.1:PORT/…` and fails to load; he pastes that address into the CLI, which validates `state` and exchanges the code | default — no tunnel, no open port, works from a phone |
| **SSH port-forward** | `ssh -L 8085:127.0.0.1:8085 control`, then the loopback listener catches the redirect directly | when the operator is at a laptop |
| **Device flow** | `urn:ietf:params:oauth:grant-type:device_code` with a TV/limited-input client | try only if YouTube scopes are accepted; one 2026 report lists YouTube among the scopes the device flow allows, but it is unverified for `youtube.upload` — do not build on it |

Regardless of route: `access_type=offline`, `include_granted_scopes=true`, PKCE `S256`, and **`prompt=consent` only when no token is
stored or the scope set changed** — a forced prompt on every run mints a new token each time and walks toward the 100-token cap.

**The mint assertion, which is the whole point:**

```python
tok = exchange(code)
if "refresh_token_expires_in" in tok:          # 604800 in Testing
    raise SystemExit("token is on a 7-day clock: user type/publishing status is wrong (D-22)")
if "refresh_token" not in tok:
    raise SystemExit("no refresh token: send access_type=offline and prompt=consent on this run")
```

A token minted while the project was in `Testing` **keeps its 7-day clock** even after the status changes. Re-consent once after any
status change; the assertion is what proves the re-consent took.

## 5. The runtime contract

| Control | Cadence | Action on failure |
| :--- | :--- | :--- |
| refresh (a real token call, not a cached check) | **daily**, ~06:00 UTC | `invalid_grant` → mark the credential `DEGRADED`, stop publishing, send **one** Telegram alert with the runbook link. No automatic re-consent, ever |
| the refresh itself | daily | doubles as the six-month keep-alive; a token used daily cannot age out |
| expiry field | at mint, and on every re-mint | a present field is a hard failure, not a warning |
| scope drift | at startup | requested scopes ≠ granted scopes → fail loudly; changing scopes silently invalidates the old grant |
| publish path | per episode | on 401, refresh once and retry once; on a second failure, quarantine the episode (`ORC-03`), do not loop |

**Never in code:** `/revoke` (it killed both grants in the observed test), repeated consent prompts, and any "self-healing" re-auth.
Re-consent is a **runbook step a human runs**, because it is the only step that needs a browser and a judgement.

## 6. When it fails anyway — the taxonomy

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `invalid_grant`, after months of health | 6 months unused, password reset, or >100 live tokens | re-mint (§4); check the canary actually ran |
| `invalid_grant`, exactly 7 days after consent | still `Testing` (or a token minted before the switch) | check the user type / publishing status, re-consent |
| `invalid_grant` with `admin_policy_enforced` | Workspace policy or Advanced Protection | not fixable by re-consent; the account must be exempted or moved |
| consent screen, `client_user_mismatch` | `Personal` project authorized by a different account | sign in as the creating account (or the channel's owner) |
| `403 quotaExceeded` | not auth at all | `R24`: stop, do not retry (§`PRE_FREEZE_GATE.md`) |

## 7. Recovery — worst case is one missed slot

The token is a **credential**, not state: losing it costs a ten-minute re-mint, never a video. Two things make that true, and both are
already in the plan: it is backed up with the database (restic → R2, `INF-09`), and the artifacts it authorised are content-addressed
and idempotent, so a re-run resumes rather than repeats. What is *not* recoverable is a lost **channel** — which is why the token lives
on the paid control plane only (`A7`, `R22`) and never on the GPU worker.

## 8. What this changes

| Artefact | Change |
| :--- | :--- |
| `PRE_FREEZE_GATE.md` G1 | solution specified; remains **open** only until the console choice is made |
| `INF-03` acceptance criterion | mint assertion + daily canary + no-auto-re-consent (`D-22`, `R25`) |
| `PUB-01` acceptance criterion | refresh-once-then-quarantine on 401 (`ORC-03`), never a loop |
| `R25` | a credential that can expire is asserted at mint, canaried daily, and re-consented by a human |

**The cost of all of this:** $0, one console page, and about ten minutes once. **The cost of not doing it:** an upload that fails on a
Sunday, an operator who cannot tell a 7-day expiry from a revoked token, and a publish path that was never actually unattended.
