# Fleet report

An optional line in the [noon Captain's update](noon-announcement.md) about
where a Disney Cruise Line ship is today, either one you follow or a random one:

> *"Meanwhile, elsewhere in the fleet, the Disney Wish is visiting Nassau,
> Bahamas, on a 3-night Bahamian cruise from Port Canaveral. It's currently 75
> degrees and cloudy there."*

> *"Meanwhile, elsewhere in the fleet, the Disney Wonder is enjoying a day at
> sea on a 4-night Baja cruise from San Diego, sailing toward Catalina Island,
> California."*

When a ship is several time zones away, it says the local time instead:
*"It's 8 in the morning there, 32 degrees and drizzly."*

## Turn it on or off

The **Fleet report** switch (`switch.cruise_director_fleet_report`, under
Settings → Devices & services → Cruise Director) is **off** by default. Flip it
from the device page or a dashboard, or in automations with `switch.turn_on` /
`switch.turn_off`. It remembers its state across restarts.

## Follow one ship

The **Fleet report ship** setting (`select.cruise_director_fleet_report_ship`,
next to the switch) picks which ship the report is about:

- **Random ship** (the default): a different ship each time.
- **A ship**, such as **Disney Wish**: that ship every day, handy while you're
  counting down to a cruise on it or have family on board.

If the followed ship isn't on that day's schedule (in dry dock, for example),
the report picks a random ship instead. Change it from the device page, a
dashboard, or an automation with `select.select_option`. It remembers its
setting across restarts.

When it's off, the noon update is exactly as before, and the horn still lands
at noon (the automation waits out the time the fleet line would have taken).

## Where the data comes from

| What | Source | Notes |
|---|---|---|
| Today's port and itinerary for each ship | [DisneyCruiseLineBlog.com](https://disneycruiselineblog.com) "Current Ship Locations" page | A fan site. Read only when the report runs, then cached for the rest of the day. No background polling |
| Port coordinates | Open-Meteo geocoding, plus a built-in table for Disney's private islands and Caribbean ports with ambiguous names | Cached |
| Weather in port | [Open-Meteo](https://open-meteo.com) | Free, no API key. In °F or °C to match your Home Assistant units |

Nothing runs in the background. With the noon automation, that's **one page
request a day**. More calls the same day use the cache. After a failed fetch
it waits at least 30 minutes before trying again. A Home Assistant restart
clears the cache, so the next report after a restart reads the page again.
Weather is fetched for the one chosen port each time a report runs.

> **Please be considerate of DisneyCruiseLineBlog.com.** It's an independent
> fan site, not an API, and every request costs it bandwidth. The built-in
> once-a-day cache keeps the load tiny, so please don't work around it:
> - Use the fleet report for occasional announcements like the noon update,
>   not on a short timer or many times an hour.
> - Don't restart Home Assistant or reload the integration just to get fresh
>   data; the ports only change once a day anyway.
> - Don't copy the page or its data into other tools or sites.
> - If you enjoy it, visit the site, which is how it keeps going.

These are **scheduled** ports, not live GPS positions. A port day reports the
weather there; a day at sea says where the ship is headed.

When picking a random ship, ships in port are three times as likely to be
picked as ships at sea, since port days come with weather.

If any source is unreachable or the page layout changes, the line is simply
left out that day and a warning is logged. The rest of the announcement plays
as usual.

## Use it elsewhere: `cruise_director.fleet_report`

The action returns the sentence plus details, for use in your own automations
or a dashboard:

```yaml
action: cruise_director.fleet_report
data:
  ship: Wish        # optional; else the Fleet report ship setting
response_variable: fleet
```

```yaml
enabled: true
message: Meanwhile, elsewhere in the fleet, the Disney Wish is visiting Nassau, ...
ship: Disney Wish
port: Nassau, Bahamas
at_sea: false
sailing: 3-Night Bahamian Cruise from Port Canaveral
next_port: Castaway Cay
temperature: 75
conditions: cloudy
```

With the switch off it returns `enabled: false` and an empty `message`, so
`{{ fleet.message }}` can be dropped into any announcement unconditionally.
To try it, use **Developer tools → Actions** with the switch on.
