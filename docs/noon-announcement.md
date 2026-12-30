# Noon Captain's update

On cruise ships the Captain gives a noon update from the bridge (position,
weather, a friendly sign-off), and then the ship's horn sounds. This blueprint
recreates that with your live weather and a random horn from your `horns`
folder.

> *"Good afternoon ladies and gentlemen, boys and girls. This is your Captain
> speaking from the bridge with our noon update. We remain docked at our home
> port, where it is currently 54 degrees and partly cloudy, with winds around 8
> miles per hour. On behalf of the officers and crew, we hope you are having a
> magical Friday. And now, in keeping with our maritime tradition, please stand
> by for the ship's horn to mark twelve noon, ship time."* 🎺

Optionally, the Captain also reports on a real Disney ship. See
[Fleet report](fleet-report.md).

## Set it up

1. Upload some horn sounds to **Media → My media → cruise_director → horns** ([Sounds](sounds.md)).
2. Import the blueprint:

   [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbdonadio%2Fcruise-director%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcruise_director%2Fnoon_captain_update.yaml)

   Or: Settings → Automations & scenes → Blueprints → **Import blueprint** →
   `https://github.com/bdonadio/cruise-director/blob/main/blueprints/automation/cruise_director/noon_captain_update.yaml`
3. **Create automation** from it:

| Input | Notes |
|---|---|
| Weather entity | Any `weather.*` entity |
| Start time | Default `11:59:06`. The Echo version takes about 35 s, plus up to 13 s reserved for the fleet report (unused time is waited out), so the horn lands near 12:00 |
| Outro folder | Default `horns` |
| Speakers | `all`, `echos` or `local` |
| Where the ship is | Finishes "We remain ___". Default: `docked at our home port` |

## Customizing

- **Days:** edit the automation and add a condition (e.g. weekends only, or only
  when someone is home).
- **Wording:** take control of the automation (⋮ → *Take control*) to edit the
  message, or copy the `cruise_director.announce` action into your own
  automation.
- **Captain's voice:** the update is read with `role: captain`. Pick that
  voice in Configure → Voices, e.g. Amazon Polly's British Brian
  ([Voices](voices.md)).
- **Fleet report:** turn on the Cruise Director **Fleet report** switch to add
  where a Disney ship is today: a random one, or the one picked in
  **Fleet report ship** ([details](fleet-report.md)).
- **Test it now:** open the automation → ⋮ → **Run actions**.

## Same thing as plain YAML

```yaml
- alias: Noon Captain's update
  triggers:
    - trigger: time
      at: "11:59:20"
  actions:
    - action: cruise_director.announce
      data:
        outro: horns
        message: >-
          Good afternoon ladies and gentlemen, boys and girls. This is your
          Captain speaking from the bridge with our noon update. It is currently
          {{ state_attr('weather.home', 'temperature') | round(0) }} degrees.
          Please stand by for the ship's horn to mark twelve noon, ship time.
```
