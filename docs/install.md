# Install

Fungo runs as a set of Docker containers on one computer with an NVIDIA GPU, and you reach it
from your phone and laptop over [Tailscale](https://tailscale.com).

## Requirements

- Linux with Docker and Docker Compose, and the NVIDIA Container Toolkit.
- An NVIDIA GPU with 24 GB of memory for the full 262k context (an RTX 3090 is the reference);
  less memory works with a shorter context, see below.
- Enough RAM for the model layers that do not fit on the GPU (the reference machine has 32 GB).
- The [Sqush](https://github.com/davidemodolo/Sqush) repository with its models downloaded.
- Tailscale on this computer and on the devices you will use Fungo from.

## Steps

```bash
git clone https://github.com/davidemodolo/fungo && cd fungo
make init          # creates .env with fresh secrets and detects your Tailscale name
# edit .env: check SQUSH_DIR, optionally NOTES_DIR and FILES_DIR
make up            # builds and starts everything (the first build compiles llama.cpp, about 10 minutes)
```

Open the address `make init` printed (`https://<this machine>.<tailnet>.ts.net`) from any device on
your tailnet and follow the wizard. It asks for the setup token that `make init` printed (also in
`.env` as `SETUP_TOKEN`), then a password, a few words about you, what each app may do,
notification hours and, optionally, an OpenRouter key.

To try it on this computer only, without Tailscale, run `make pc-up` and open
<http://127.0.0.1:8088>.

## Tailscale HTTPS

The app needs HTTPS for the camera, the microphone and to be installable. In the Tailscale admin
console enable **MagicDNS** and **HTTPS Certificates**. Caddy then gets the certificate of the
`*.ts.net` name from the host's Tailscale (`compose.tailscale.yaml` mounts its socket).

!!! warning "Your machine name becomes public"
    Enabling HTTPS certificates publishes the machine name in public certificate transparency
    logs. Give the machine a neutral name first (*Machines, Edit machine name* in the admin
    console), then run `make init` again: it picks up the new name.

## When the GPU is shared

Sqush at the full 262k context needs about 22.8 GB of VRAM. If another program holds GPU memory
the model will not load: lower `SQUSH_CTX` in `.env` (for example `65536`) or free the GPU. To use
a Sqush that already runs on the host, remove `COMPOSE_PROFILES=local` from `.env` and set
`SQUSH_URL=http://host.docker.internal:8080`.

## Phone notifications

Install the **ntfy** app, add the server and credentials shown at the end of the wizard (or in
*Menu, Settings*) and subscribe to the topic. Approval requests arrive with Approve and Deny
buttons.

## Cloud model (optional)

Fungo works fully offline. For a cloud model too, for when the local one is busy or for a harder
question, create a key at [openrouter.ai/keys](https://openrouter.ai/keys), add some credit and
paste it in the wizard or in *Menu, Settings*. The default model is `anthropic/claude-haiku-5.5`;
`qwen/qwen4-35b-a3b` is the same model as the local one for a few cents. Fungo checks the key and
the model before saving them. What can reach the cloud is explained in
[Security and privacy](security.md#what-can-reach-the-cloud).

## Updating

```bash
git pull
make up
```

Your data stays in `data/`. Read the release notes first: an alpha can change how things are
stored.
