# seleniumbase-docker

A small HTTP service that renders pages with [SeleniumBase](https://seleniumbase.io) in Pure CDP Mode: send a URL, get the HTML.

## Quick Start

### With Docker Compose

```yaml
services:
  seleniumbase:
    build: ./seleniumbase
    container_name: seleniumbase
    restart: always
    shm_size: 2gb
    ports:
      - "127.0.0.1:3000:3000"
```

```bash
docker compose up -d --build seleniumbase
```

### With Docker directly

```bash
docker build -t seleniumbase .
docker run -d --name seleniumbase --shm-size=2g --restart always \
  -p 127.0.0.1:3000:3000 seleniumbase
```

## API

`POST /content`, modelled on Browserless's endpoint of the same name.

```bash
curl -X POST http://localhost:3000/content \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com/"}'
```

| Body field        | Description                                                  |
| ----------------- | ------------------------------------------------------------ |
| `url`             | Required. `http` or `https`.                                 |
| `waitForSelector` | `{"selector": "h1", "timeout": 5000}`                        |
| `waitForTimeout`  | Extra wait in ms after loading, up to 60000.                 |
| `solve`           | `true` calls `sb.solve_captcha()` before returning the HTML. |

Other Browserless fields, including `gotoOptions`, are ignored.

| Status        | Meaning                                                              |
| ------------- | -------------------------------------------------------------------- |
| `200`         | Rendered HTML. It does not report the target site's own status code. |
| `400` / `401` | Bad request / bad or missing token.                                  |
| `408`         | Selector not found, or the request took too long.                    |
| `429`         | Still busy after waiting 30 seconds.                                 |
| `502`         | The page or the browser failed. See `docker logs seleniumbase`.      |

`solve_captcha()` clicks checkboxes and handles some sliders. It does not solve image challenges, and success is not guaranteed or reported. Check the returned HTML, or use `waitForSelector` on something that only appears once you are through.

## Configuration

| Environment Variable | Default  | Description                                                       |
| -------------------- | -------- | ----------------------------------------------------------------- |
| `API_PORT`           | `3000`   | Port for the HTTP API.                                            |
| `API_TOKEN`          | _(none)_ | If set, requests need `?token=...`.                               |
| `API_TIMEOUT`        | `120`    | Seconds allowed per request.                                      |
| `API_CONCURRENCY`    | `1`      | Browsers running at once. They share one virtual display.         |
| `PROXY`              | _(none)_ | Proxy for the browser, e.g. `host:port` or `user:pass@host:port`. |

## Security

The API can fetch any address the container can reach, including internal ones, and Chromium runs without its sandbox. Keep the port on `127.0.0.1` or a private Docker network, and set `API_TOKEN` if others can reach it.
