# Public access

Echos can't download audio from your home network. When an Echo plays
`<audio src="…">`, **Amazon's cloud** downloads the file and streams it to the
Echo. The Alexa skill also has to be reachable by Amazon. So this path must be
on the internet, over HTTPS with a publicly trusted certificate:

```
https://<your public url>/api/cruise_director/public/
```

**Only that path needs to be public.** It serves nothing but generated audio
and the signature-verified skill endpoint (see
[How it works → Security](how-it-works.md#security-model)).

Pick whichever matches what you already have.

| Option | Cost | What becomes public |
|---|---|---|
| [Nabu Casa](#nabu-casa) | Subscription | Your whole HA (already the case if you use it) |
| [Tailscale Funnel](#tailscale-funnel) | Free | Just `/api/cruise_director/public/` (Tailscale on a Docker host), or all of HA (Tailscale add-on) |
| [Cloudflare Tunnel](#cloudflare-tunnel) | Free (needs a domain on Cloudflare) | Your HA hostname. Can be limited to the path with a WAF rule |
| [Your own reverse proxy](#reverse-proxy) | – | Whatever you route. Route only the path |

## Nabu Casa

If **Remote UI** is on (Settings → Home Assistant Cloud), you're done. Use your
`https://xxxxxxxx.ui.nabu.casa` URL as the **Public URL**.

## Tailscale Funnel

Funnel publishes a service on your tailnet to the internet at
`https://<machine>.<tailnet>.ts.net`, without port forwarding.

**Allow Funnel** in the tailnet policy (admin console → Access controls). Merge
into `nodeAttrs`:

```json
"nodeAttrs": [
  { "target": ["autogroup:member"], "attr": ["funnel"] }
]
```

Also enable MagicDNS and HTTPS certificates (admin console → DNS).

### Tailscale on the host or in its own container (Docker / Core installs)

Publish **only the Cruise Director path**:

```sh
sudo tailscale funnel --bg --set-path /api/cruise_director/public/ \
  http://127.0.0.1:8123/api/cruise_director/public/
tailscale funnel status
```

Or, for a Tailscale container using `TS_SERVE_CONFIG`, add a handler to the serve
config:

```json
{
  "TCP": { "443": { "HTTPS": true } },
  "Web": {
    "${TS_CERT_DOMAIN}:443": {
      "Handlers": {
        "/api/cruise_director/public/": { "Proxy": "http://127.0.0.1:8123/api/cruise_director/public/" }
      }
    }
  },
  "AllowFunnel": { "${TS_CERT_DOMAIN}:443": true }
}
```

Public URL: `https://<machine>.<tailnet>.ts.net`

HA needs to trust the proxy, since Tailscale adds `X-Forwarded-For`:

```yaml
http:
  use_x_forwarded_for: true
  trusted_proxies:
    - 127.0.0.1
    - ::1
```

### Home Assistant OS (Tailscale add-on)

The official Tailscale add-on can turn on Funnel for Home Assistant
(add-on configuration: enable the proxy and Funnel). This publishes **all of
Home Assistant** at `https://<machine>.<tailnet>.ts.net`, protected by HA's
login, the same exposure as Nabu Casa. Follow the add-on's documentation for the
current options and the `http:` / `trusted_proxies` settings it requires.

## Cloudflare Tunnel

Route a hostname (e.g. `ha.example.com`) to `http://<ha-ip>:8123` with
`cloudflared` (the Cloudflared add-on on HA OS, or a container). To expose only
the Cruise Director path, add a Cloudflare WAF custom rule that blocks requests
where *Hostname equals `ha.example.com`* and *URI Path does not start with
`/api/cruise_director/public/`*.

Set `trusted_proxies` in HA for the cloudflared address, as its documentation
describes.

## Reverse proxy

Nginx, Caddy, Traefik, etc. with a real certificate (Let's Encrypt). Forward
`/api/cruise_director/public/` to HA unchanged. Example (Caddy):

```
announce.example.com {
    handle /api/cruise_director/public/* {
        reverse_proxy 192.168.1.10:8123
    }
    respond 404
}
```

Self-signed certificates **won't work**; Amazon requires a trusted CA.

## Test

From a phone **on cellular** (Wi-Fi off), or any outside network:

| URL | Expected |
|---|---|
| `https://<public url>/api/cruise_director/public/sounds/nope.mp3` | **404** from Home Assistant (the path reaches HA) |
| `https://<public url>/api/cruise_director/public/sounds/chime-default.mp3` | Downloads, after the first announcement has generated it |

If the first URL times out or shows a tunnel/proxy error page, Amazon can't reach
it either.
