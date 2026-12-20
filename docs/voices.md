# Voices

Text announcements can be read in **Alexa's own voice** (the default) or by
any **text-to-speech engine in Home Assistant**: Amazon Polly, ElevenLabs,
Microsoft Azure, Google Cloud, Piper and others.

There are two voice roles:

| Role | Used by |
|---|---|
| **Captain** | Announcements that ask for it with `role: captain`, e.g. the [noon update](noon-announcement.md) |
| **Cruise Director** | Everything else: the Alexa skill, automations, the text API |

iPhone Shortcut recordings always play as recorded.

## Choosing voices

**Settings → Devices & services → Cruise Director → Configure → Voices**.
During first setup the same page appears after the main one if Home Assistant
already has a text-to-speech engine.

| Field | |
|---|---|
| Engine | **Alexa's own voice**, or a text-to-speech engine |
| Voice | The engine's voice name or ID, e.g. `Brian`. Pick from the list or type any name. Empty uses the engine's default |
| Language | Optional, e.g. `en-GB`. Usually not needed |

The voice list shows the voices the engine reports. If you change the engine,
**Submit** once and reopen Voices to get the new engine's list. Typing a
name always works, including voices newer than this integration.

To use a different voice for one announcement:

```yaml
action: cruise_director.announce
data:
  message: Dinner is served.
  role: director      # or captain
  voice: Matthew      # optional override
```

## How it works

With an engine selected, Cruise Director asks Home Assistant for the speech
audio, joins it to the chime as one MP3 in Alexa's format, and plays it on the
Echos (and local speakers), followed by the outro. It's the same path as the
iPhone recordings.

- **It starts a second or two later** than Alexa's voice, because the speech
  is generated first.
- **If the engine fails** (outage, bad key, unknown voice), the announcement
  is read in Alexa's voice instead. A **"Captain voice failed"** or **"Cruise
  Director voice failed"** issue appears under **Settings → System → Repairs**
  with the engine's error, and it clears itself the next time that voice works.
- Alexa's own voice can't be used with a different voice per role. The voice
  tags Alexa supports inside announcements only offer older, more robotic
  voices, so this integration doesn't use them.

## Which engine?

| Engine | Naturalness | Cost (about 20k characters a month) | Notes |
|---|---|---|---|
| Alexa's own voice | Very good on Alexa+ | Free | No setup. One voice for both roles |
| Amazon Polly (generative) | Very good | About $0.60 a month | British, US, Australian and more. Setup below |
| ElevenLabs | Best | Paid plan for this volume | Set up from the HA integrations page |
| Microsoft Azure / Google Cloud | Very good | Free tiers cover this | Cloud accounts and keys |
| Piper (local) | Fair | Free, runs on your hardware | No cloud. Fine on small x86 boxes |

Prices change; check each provider.

## Amazon Polly (generative voices)

### 1. AWS key that can only use Polly

1. Sign in at the AWS console, open **IAM → Users → Create user**. Name it
   e.g. `home-assistant-polly` and **don't** give it console access.
2. Create the user without attaching policies, then open it → **Add
   permissions → Create inline policy → JSON**:

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Effect": "Allow",
       "Action": ["polly:SynthesizeSpeech", "polly:DescribeVoices"],
       "Resource": "*"
     }]
   }
   ```
3. **Security credentials → Create access key → Application running outside
   AWS.** Copy the key ID and the secret.
4. Optional: **Billing → Budgets**, a small monthly budget with an email alert.

### 2. Home Assistant

`secrets.yaml`:

```yaml
polly_access_key_id: AKIA...
polly_secret_access_key: ...
```

`configuration.yaml` (add to an existing `tts:` list if you have one):

```yaml
tts:
  - platform: amazon_polly
    aws_access_key_id: !secret polly_access_key_id
    aws_secret_access_key: !secret polly_secret_access_key
    region_name: us-east-1   # a region with generative voices
    engine: generative
    voice: Matthew           # default; Cruise Director picks per role
```

Restart Home Assistant, then pick **Amazon Polly (amazon_polly)** in
Configure → Voices.

**Generative English voices** (2026): US: Matthew, Stephen, Kenneth, Nate,
Ruth, Joanna, Danielle, Salli, Tiffany. British: Brian, Amy. Australian:
Russell, Curtis, Olivia. Amazon adds more over time; type any new name.
Cruise Director fills in Polly's language from the voice (Brian → en-GB).
Use the Language field for voices it doesn't know.

## Other engines

Set the engine up in Home Assistant as usual (most are added under
**Settings → Devices & services**), restart if its docs say so, then select it
in Configure → Voices. Engines that report their voices (ElevenLabs, Azure,
Google Cloud, Piper) show them in the voice list.

## Troubleshooting

- **Still hearing Alexa's voice:** check **Settings → System → Repairs**
  (or the log, `Speaking with … failed, using Alexa's voice`) for the engine's
  error, such as an unknown voice, a language mismatch or a bad key.
- **Polly: "language not supported":** set Language to the voice's language
  (e.g. `en-AU` for Olivia).
- **The engine isn't in the list:** make sure it loaded (Settings → System →
  Logs) and restart Home Assistant after adding YAML-configured engines.
