# Model Proxy Setup for GitHub Actions

## What MODEL_PROXY_URL means

MODEL_PROXY_URL points to a running LiteLLM proxy that serves the Google-sponsored
models. It is NOT created by setting the env var. You must run the proxy somewhere.

## Option 1: Google Cloud Vertex AI (recommended)

### Prerequisites
- Google Cloud project with Vertex AI API enabled
- Service account with `roles/aiplatform.user`
- Workload Identity Federation (recommended) or service account key

### Steps
1. Create a GCP project: https://console.cloud.google.com
2. Enable Vertex AI API: `gcloud services enable aiplatform.googleapis.com`
3. Create a service account: `gcloud iam service-accounts create ple-proxy`
4. Grant role: `gcloud projects add-iam-policy-binding PROJECT --member=serviceAccount:ple-proxy@PROJECT.iam.gserviceaccount.com --role=roles/aiplatform.user`
5. Set up Workload Identity Federation (recommended) or create a key

### GitHub Actions secrets needed
- `GCP_PROJECT_ID`: your Google Cloud project ID
- `GCP_SERVICE_ACCOUNT`: ple-proxy@PROJECT.iam.gserviceaccount.com
- `GCP_WORKLOAD_IDENTITY_PROVIDER`: projects/PROJECT/locations/global/workloadIdentityPools/POOL/providers/PROVIDER
- `MODEL_PROXY_KEY`: a random hex string (openssl rand -hex 24)

### Workflow addition (for kit-check or eval jobs)
```yaml
- name: Authenticate to Google Cloud
  uses: google-github-actions/auth@v2
  with:
    workload_identity_provider: ${{ secrets.GCP_WORKLOAD_IDENTITY_PROVIDER }}
    service_account: ${{ secrets.GCP_SERVICE_ACCOUNT }}

- name: Start model proxy
  run: |
    cd /tmp/ple
    export VERTEXAI_PROJECT=${{ secrets.GCP_PROJECT_ID }}
    export MODEL_PROXY_KEY=${{ secrets.MODEL_PROXY_KEY }}
    kit/model_proxy/start.sh &
    # Wait for proxy to start
    for i in $(seq 1 30); do
      curl -s http://localhost:4000/health && break
      sleep 2
    done
  env:
    MODEL_PROXY_URL: http://localhost:4000

- name: Run kit check
  run: |
    cd /tmp/ple
    uv run python -m kit check $GITHUB_WORKSPACE
  env:
    MODEL_PROXY_URL: http://localhost:4000
    MODEL_PROXY_KEY: ${{ secrets.MODEL_PROXY_KEY }}
```

## Option 2: External authorized proxy

If someone in your team already runs a proxy:
- Set `MODEL_PROXY_URL` to the proxy URL
- Set `MODEL_PROXY_KEY` to the proxy key
- No GCP setup needed

## Option 3: Local model (dev only, not for submission)

For testing harness logic without GCP:
- Use any OpenAI-compatible proxy
- Set model_api to a local model in submission.yaml (local runs only)
- Results will NOT count for the competition

## Cost warning

Vertex AI calls are billed to your GCP project. The 29-task dev set uses
significant tokens. Estimate costs before running.

## Judge access

The eval runner needs a judge model for rubric tasks. Options:
1. JUDGE_BASE_URL + JUDGE_API_KEY (separate endpoint)
2. MODEL_PROXY_URL + MODEL_PROXY_KEY (uses the same proxy, requests claude-opus-5-5-judge)
3. Your entry's own model (local-only)

For GitHub Actions, option 2 is simplest if the proxy is running.