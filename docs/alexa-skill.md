# Alexa skill: "Alexa, open Cruise Director"

A private custom skill that you create in your own Amazon developer account and
**never publish**. Skills in development mode work on every Echo registered to
that same Amazon account. Amazon hosts only the voice model; the skill's logic
runs in Cruise Director.

**What it does:** "Alexa, open Cruise Director" → *"What's the announcement?"* →
you say it → chime + Alexa reads your message on every Echo.

Amazon gives skills only the **transcribed text**, so this uses Alexa's voice.
For your own voice, use the [iPhone Shortcut](iphone-shortcut.md).

## Before you start

- [Public access](public-access.md) working
- Cruise Director installed and a text announcement tested

## Create the skill (about 10 minutes, free)

1. Go to <https://developer.amazon.com/alexa/console/ask> and sign in with the
   **same Amazon account your Echos use**. Create the developer profile if
   asked; it's free.
2. **Create Skill**
   - Skill name: `Cruise Director`
   - Primary locale: **English (US)**
   - Experience: **Other** → Model: **Custom** → Hosting: **Provision your own**
   - Template: **Start from Scratch** → **Create Skill**
3. **Interaction model.** Left menu: **Interaction Model → JSON Editor**. Replace
   everything with the contents of
   [`skill/interaction-model.json`](../skill/interaction-model.json), then
   **Save** → **Build skill**. Wait for *Build successful*.
4. **Endpoint.** Left menu: **Endpoint**
   - Service endpoint type: **HTTPS**
   - Default Region: `https://<your public url>/api/cruise_director/public/alexa`
   - SSL certificate type: **My development endpoint has a certificate from a
     trusted certificate authority**
   - **Save**
5. **Skill ID.** Copy the **Your Skill ID** value (`amzn1.ask.skill.…`) from the
   Endpoint page, then paste it into **Home Assistant → Cruise Director →
   Configure → Speakers & connection → Alexa skill ID**. Requests for any other skill ID are rejected.
6. **Enable testing.** **Test** tab (top) → *Skill testing is enabled in*:
   **Development**.

## Test

- In the console's **Test** tab, type `open cruise director`. Alexa should
  answer "What's the announcement?" Then type `dinner is ready`.
- Then say it to a real Echo: **"Alexa, open Cruise Director."**

Home Assistant logs `Rejected Alexa request: …` for requests that fail
verification. Seeing that for your own test means the skill ID or the public URL
is wrong.

## Changing the name

The invocation name lives in `invocationName` in the JSON. It must be two or
more words, and it **must not collide with built-in Alexa features**. For example,
"ship announcement" gets routed to Alexa's own Announcements feature and never
reaches the skill. After editing: **Save → Build skill**.

## Alexa caveats

Echos upgraded to **Alexa+** (Amazon's AI Alexa) route custom skills less
predictably:

- **"Alexa, open Cruise Director"** is the most reliable phrasing. Teach that one.
- One-shot phrasing ("Alexa, ask Cruise Director to announce dinner is ready")
  is often answered by Alexa+ itself instead of the skill.
- The Alexa **app chat** may answer on its own ("I can't open the cruise director
  page…"). Test on an actual Echo.
- **Skills in development don't appear in the Routines skill list.** A routine
  using *Custom action* "open cruise director" may also be reinterpreted.
- Occasionally one Echo won't route to the skill while others do. Check that it's
  on the same account and language.

To see what an Echo actually heard, check its `last_called_summary` attribute in
Developer tools → States (from Alexa Media Player).

## Sharing with others

Each household creates its **own** skill in its own developer account (steps
above). Development skills only work for the account that created them.

### Why isn't there a public skill?

A published skill has **one endpoint** for everyone who enables it. If you
published yours, your friends' announcements would be sent to *your* Home
Assistant and play in *your* house.

Making one public skill serve many homes would need:

- **Account linking**, so each person signs in to their own Home Assistant when
  enabling the skill. Amazon allows only one fixed sign-in URL per skill, so it
  can't point directly at everyone's different HA addresses.
- **A cloud relay** (e.g. AWS Lambda) that receives every request and forwards
  it to the right home, holding everyone's HA credentials.
- **Amazon certification**: privacy policy, terms, a working reviewer account,
  and content review.
- **Someone to run it** indefinitely: uptime, security, costs and Amazon policy
  changes.

That's essentially what Nabu Casa does for Home Assistant's official Alexa
support. **Beta testing** doesn't help either: it invites testers by email but
still uses the one endpoint.

A private skill per household is free, takes about 10 minutes, and keeps each
home's announcements on its own Echos. Other self-hosted Alexa and Home
Assistant projects use the same approach.
