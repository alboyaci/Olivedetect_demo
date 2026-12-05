# OliveDetect

Olive leaf disease inspection app, deployed on Azure with Terraform and GitHub Actions.

OliveDetect grew out of my M.Sc. thesis at Dokuz Eylül University, *Detection and Classification of Olive Quality and Diseases by Deep Learning Methods* (2025). The thesis pipeline segments field photos with the Segment Anything Model (SAM), filters non-leaf objects with an autoencoder, and classifies each leaf with a CNN (87% accuracy on real field images). This repo turns that research into a small production-style service.

> **Status:** the cloud infrastructure and CI/CD are live. Inference currently runs a **lightweight stand-in pipeline** (OpenCV) with the same interface as the real models; swapping in the trained SAM, autoencoder and CNN weights from Blob Storage is the next milestone.

## Architecture

```mermaid
flowchart LR
    dev[Push to main] --> ci[GitHub Actions CI<br/>lint · tests · Docker build · smoke test]
    ci --> ghcr[(GitHub Container Registry)]
    ci --> deploy[Deploy workflow<br/>OIDC login, no stored secrets]
    deploy --> aca[Azure Container Apps<br/>scale 0 → 1]
    ghcr --> aca
    aca --> logs[Log Analytics]
    blob[(Blob Storage<br/>versioned model weights)] -. managed identity .-> aca
    user((User)) --> aca
```

All Azure resources are defined in [`infra/terraform`](infra/terraform).

## Features

- Upload an orchard photo and get per-leaf segmentation, a disease heat-map and a verdict
- Track orchards and inspection history (SQLite)
- Analytics dashboard
- English and Turkish UI

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Or with Docker:

```bash
docker build -t olivedetect .
docker run -p 8501:8501 olivedetect
```

Open http://localhost:8501.

## Tests

```bash
ruff check .
pytest -q
```

## CI/CD

| Workflow | Trigger | What it does |
|---|---|---|
| `CI` | every push and PR | Ruff lint → pytest → Docker build → container health check → push image to GHCR (main only) |
| `Deploy` | CI succeeds on main, or manual | Logs in to Azure with OIDC, rolls out the new image as a Container Apps revision, then checks the public health endpoint |

## Deploy your own copy

Prerequisites: Azure subscription, [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli), [Terraform](https://developer.hashicorp.com/terraform/install) ≥ 1.6.

1. Push to `main` once so CI publishes the first image. In GitHub, open **Packages → olivedetect_demo → Package settings** and set visibility to **Public** so Container Apps can pull it.
2. Provision Azure:
   ```bash
   az login
   cd infra/terraform
   cp terraform.tfvars.example terraform.tfvars   # set subscription_id
   terraform init
   terraform apply
   terraform output github_variables
   ```
3. In GitHub, create an environment named **production** (*Settings → Environments*), then add each value from `github_variables` as a repository variable (*Settings → Secrets and variables → Actions → Variables*).
4. Run the **Deploy** workflow, or push to `main`. The app URL is in `terraform output app_url`.

To tear everything down: `terraform destroy`.

## Design decisions

- **Azure Container Apps instead of AKS.** One small service doesn't need a Kubernetes cluster to manage. Container Apps runs on Kubernetes under the hood, scales to zero when idle (near-zero cost) and keeps the deploy model simple.
- **OIDC instead of stored credentials.** GitHub Actions gets a short-lived token through a federated identity that is limited to this repo's `production` environment and to one resource group.
- **Model weights outside git.** Weights are hundreds of MB and change on a different cadence from code. They live in versioned Blob Storage, read by the app's managed identity, so no storage keys exist anywhere.
- **Terraform ignores the image tag.** CI/CD owns rollouts; Terraform owns infrastructure. This keeps `terraform apply` from rolling back a deployment.
- **Single replica for now.** SQLite lives on the container's disk, so data resets on restart. Moving to Azure Database for PostgreSQL is on the roadmap.

## Roadmap

- [ ] Load the trained SAM, autoencoder and CNN models from Blob Storage
- [ ] Evaluate newer segmentation and classification models (e.g. SAM 2, vision transformers)
- [ ] Persist data in Azure Database for PostgreSQL
- [ ] Remote Terraform state in Azure Storage
- [ ] Monitoring dashboard and alerts (request latency, error rate)

## Project structure

```
app.py, pages/        Streamlit UI
pipeline.py           Inference pipeline (SAM → autoencoder → CNN interface)
database.py           SQLite persistence
report.py             PDF/inspection reports
tests/                Pytest suite
Dockerfile            Container image
infra/terraform/      Azure infrastructure
.github/workflows/    CI and deploy pipelines
```
