# Public HTTPS (Tailscale Funnel)

Amazon has to download every clip, chime and horn, and has to reach the skill
endpoint, so the container's **public listener** (`127.0.0.1:8096`) needs a
public HTTPS URL with a trusted certificate. It binds to localhost only; the
tunnel is the sole way in. **No router port forwarding is needed.**

The URL you get here is `PUBLIC_BASE_URL` in `.env`, and `<url>/alexa` is the
skill endpoint.

## Option A: Tailscale Funnel (free)

1. **Allow Funnel in the tailnet policy.** Admin console → Access controls, add
   (or merge into an existing `nodeAttrs`):
   ```json
   "nodeAttrs": [
     { "target": ["autogroup:member"], "attr": ["funnel"] }
   ]
   ```
   Also make sure MagicDNS and HTTPS certificates are enabled (DNS page).

2. **Point Funnel at port 8096** on the Docker host.

   *Tailscale installed on the host:*
   ```sh
   sudo tailscale funnel --bg http://127.0.0.1:8096
   tailscale funnel status
   ```

   *Tailscale running as a container* (`network_mode: host`, `TS_SERVE_CONFIG`
   pointing at a mounted file, e.g. `/config/serve-config.json`):
   ```json
   {"TCP":{"443":{"HTTPS":true}},
    "Web":{"${TS_CERT_DOMAIN}:443":{"Handlers":{"/":{"Proxy":"http://127.0.0.1:8096"}}}},
    "AllowFunnel":{"${TS_CERT_DOMAIN}:443":true}}
   ```
   The container watches this file, so no restart is needed. **Don't recreate
   the tailscale container just to apply it.** Recreating can drop settings
   like advertised routes if they aren't in the compose env.

3. **Test from outside your network** (e.g. phone on cellular, Wi-Fi off):
   `https://<machine>.<tailnet>.ts.net/health` should be **404** (health is
   private-only), and once a chime exists,
   `https://<machine>.<tailnet>.ts.net/chimes/<name>.mp3` should download.

**Exposure:** only what port 8096 serves (see README). Expect internet scanners
in the logs hitting `/index.php` etc.; they all get 404.

**Undo:** `tailscale funnel reset` (or delete the serve-config file and run
`tailscale serve reset` in the container).

## Option B: Cloudflare Tunnel

If you already use Cloudflare for a domain: create a tunnel (`cloudflared`) with a
public hostname such as `announce.example.com` → `http://127.0.0.1:8096`. Set
`PUBLIC_BASE_URL=https://announce.example.com`. Cloudflare's certificate is
trusted by Amazon.

## Not an option: Nabu Casa

Home Assistant Cloud remote access only proxies Home Assistant itself, not other
services on the host, so it can't serve this container's files.
