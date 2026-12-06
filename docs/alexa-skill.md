# Alexa skill: "Alexa, open Cruise Director"

A private custom skill, never published. It stays in **development** mode, which
works on every Echo on the developer's own Amazon account. The skill code runs
in the container (`POST /alexa` on the public listener); Amazon only hosts the
interaction model.

**Flow:** "Alexa, open Cruise Director" → Alexa: "What's the announcement?" →
you say it → chime + Alexa reads the message on every Echo (and TTS on local
speakers). Alexa only receives the *transcribed text*, so this path uses Alexa's
voice, not yours. Use the iPhone Shortcut for your own voice.

## Prerequisites

- Public HTTPS working ([public-https.md](public-https.md))
- The container running and the HA package installed

## Create the skill (about 10 minutes, free)

1. Go to <https://developer.amazon.com/alexa/console/ask> and sign in with **the
   same Amazon account your Echos use**. Create a developer account if asked;
   it's free.
2. **Create Skill**
   - Name: `Cruise Director`. Primary locale: **English (US)**.
   - Experience: **Other** → Model: **Custom** → Hosting: **Provision your own**.
   - Template: **Start from Scratch** → **Create Skill**.
3. **Build** tab → Interaction Model → **JSON Editor**. Replace everything with
   [`skill/interaction-model.json`](../skill/interaction-model.json) →
   **Save** → **Build skill**. Wait for "Build successful".
4. **Endpoint** (left menu):
   - Service endpoint type: **HTTPS**
   - Default Region: `https://<your-public-host>/alexa`
   - SSL certificate type: **"My development endpoint has a certificate from a
     trusted certificate authority"**
   - **Save**.
5. On the same page, copy the **Skill ID** (`amzn1.ask.skill.…`) into `.env`
   as `ALEXA_SKILL_ID`, then `docker compose up -d`. The container rejects
   requests for any other skill ID, and any request not signed by Amazon.
6. **Test** tab → set "Skill testing is enabled in" to **Development**.
7. Test in the console simulator by typing `open cruise director`, then on an Echo.

Container logs show `rejected /alexa request: …` for anything that fails
verification, including internet scanners. That's expected.

## Changing the invocation name

`invocationName` in the JSON must be two or more words and **must not collide
with built-in Alexa features**. The first version used "ship announcement", and
Alexa routed it to the built-in Announcements feature; the request never reached
the skill. "cruise director" doesn't collide. After changing it: Save → Build.

## Alexa+ caveats

Echos upgraded to **Alexa+** (the AI version) treat skills differently:

- **"Alexa, open Cruise Director"** works reliably. Prefer that exact phrasing.
- One-shot forms like "Alexa, ask Cruise Director to announce dinner is ready"
  are often reinterpreted by Alexa+ instead of reaching the skill.
- The Alexa **app chat** may answer itself ("I can't open the cruise director
  page…") rather than launching the skill. Test on an actual Echo.
- **Skills in development don't appear in a routine's Skills list.** A routine
  with a *Custom action* "open cruise director" may also be reinterpreted.
- Some devices may not route to the skill at all even when others do (seen on
  an Echo Dot while an Echo Show worked). Check Alexa app → device settings →
  the device is on the same account and language.

Debugging tip: Alexa Media Player exposes what each Echo heard in the
`last_called_summary` attribute of the Echo's `media_player` entity. Check it
in Developer tools → States to see whether Alexa transcribed the invocation
correctly.
