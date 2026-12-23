# Deploying ScopePilot AI on Oracle Cloud Infrastructure (OCI)

This guide covers a production-ready deployment of **ScopePilot AI** on **Oracle Cloud Infrastructure (OCI)** supporting two compute paths:
1. **Option A — OCI Container Instances (Fastest / Lean Ops)** for MVP & small-to-medium teams.
2. **Option B — OCI Kubernetes Engine (OKE)** for multi-availability-domain auto-scaling and enterprise HA.

---

## 1. Target OCI Reference Architecture

```mermaid
flowchart LR
    Users[Enterprise Clients] --> WAF[OCI WAF + Flexible Load Balancer]
    WAF --> FE[Angular SPA / Nginx or OCI Object Storage + CDN]
    WAF --> BE[FastAPI + LangGraph Backend]
    BE --> MCP[Standalone FastMCP Server]
    BE --> QDR[Qdrant Vector DB on OKE / Block Volume]
    BE --> DB[(OCI Database with PostgreSQL / Autonomous DB)]
    MCP --> DB
    MCP --> QDR
    BE --> VAULT[OCI Vault Secrets & KMS]
    BE --> OBJ[OCI Object Storage: PDF/XLSX Exports & LoRA Adapters]
```

---

## 2. Prerequisites & OCIR (Container Registry) Push

```bash
export OCI_REGION="me-jeddah-1"          # or eu-frankfurt-1 / us-ashburn-1
export OCI_NAMESPACE="<your-tenancy-ns>"
export COMPARTMENT_OCID="ocid1.compartment.oc1..xxxx"
export OCIR_BASE="${OCI_REGION}.ocir.io/${OCI_NAMESPACE}/scopepilot"

# Authenticate Docker with OCI Container Registry (use OCI Auth Token)
docker login ${OCI_REGION}.ocir.io -u "${OCI_NAMESPACE}/<username>"

# Build and push all 3 ScopePilot images
docker build -f backend/Dockerfile    -t ${OCIR_BASE}/backend:v1.0.0 .
docker build -f mcp_server/Dockerfile -t ${OCIR_BASE}/mcp-server:v1.0.0 .
docker build -f frontend/Dockerfile   -t ${OCIR_BASE}/frontend:v1.0.0 .

docker push ${OCIR_BASE}/backend:v1.0.0
docker push ${OCIR_BASE}/mcp-server:v1.0.0
docker push ${OCIR_BASE}/frontend:v1.0.0
```

---

## 3. Secrets Governance with OCI Vault

Store all API keys, DB passwords, and Langfuse credentials in **OCI Vault** (never hardcode in manifests):

```bash
# Create Vault & Master Encryption Key
oci kms management vault create \
  --compartment-id "$COMPARTMENT_OCID" \
  --display-name "scopepilot-vault" \
  --vault-type DEFAULT

# Store secrets (base64 encoded)
oci vault secret create-base64 \
  --compartment-id "$COMPARTMENT_OCID" \
  --vault-id "$VAULT_OCID" \
  --key-id "$KMS_KEY_OCID" \
  --secret-name "scopepilot-openai-api-key" \
  --secret-content-content "$(printf '%s' "$OPENAI_API_KEY" | base64 -w0)"

oci vault secret create-base64 \
  --compartment-id "$COMPARTMENT_OCID" \
  --vault-id "$VAULT_OCID" \
  --key-id "$KMS_KEY_OCID" \
  --secret-name "scopepilot-db-url" \
  --secret-content-content "$(printf '%s' "$DATABASE_URL" | base64 -w0)"
```

---

## 4. Database Layer (OCI Database with PostgreSQL / Autonomous DB)

### Recommended: OCI Database with PostgreSQL (Fully Managed HA)
```bash
oci psql db-system create \
  --compartment-id "$COMPARTMENT_OCID" \
  --display-name "scopepilot-postgres" \
  --db-version "16" \
  --shape "PostgreSQL.VM.Standard.E4.Flex" \
  --instance-ocpu-count 2 \
  --instance-memory-size-in-gbs 16 \
  --instance-count 2 \
  --network-details "{\"subnetId\":\"${PRIVATE_SUBNET_OCID}\"}" \
  --credentials '{"username":"scopepilot","passwordDetails":{"passwordType":"VAULT_SECRET","secretId":"'"$DB_PASSWORD_SECRET_OCID"'"}}'
```
- **Alternative (Autonomous Database / ATP):** Use Oracle Autonomous Transaction Processing for enterprise Oracle estates with `oracledb` SQLAlchemy dialect or keep PostgreSQL for zero-friction `asyncpg` compatibility.

---

## 5. Object Storage for Exports & Fine-Tuned LoRA Artifacts

```bash
oci os bucket create \
  --compartment-id "$COMPARTMENT_OCID" \
  --name "scopepilot-artifacts" \
  --public-access-type NoPublicAccess \
  --versioning Enabled

# Upload fine-tuned LoRA adapter bundle
oci os object bulk-upload \
  --bucket-name "scopepilot-artifacts" \
  --src-dir ml_training/artifacts/lora_classifier \
  --prefix "models/lora_classifier/"
```

---

## 6. Compute Deployment

### Option A: OCI Container Instances (Lean Serverless Containers)
```bash
oci container-instances container-instance create \
  --compartment-id "$COMPARTMENT_OCID" \
  --availability-domain "$AD_NAME" \
  --display-name "scopepilot-stack" \
  --shape "CI.Standard.E4.Flex" \
  --shape-config '{"ocpus":2,"memoryInGBs":8}' \
  --vnics "[{\"subnetId\":\"${PUBLIC_SUBNET_OCID}\",\"isPublicIpAssigned\":true}]" \
  --containers "[
    {
      \"displayName\":\"qdrant\",
      \"imageUrl\":\"docker.io/qdrant/qdrant:v1.12.4\"
    },
    {
      \"displayName\":\"mcp-server\",
      \"imageUrl\":\"${OCIR_BASE}/mcp-server:v1.0.0\",
      \"environmentVariables\":{\"QDRANT_URL\":\"http://127.0.0.1:6333\",\"DATABASE_URL\":\"${DATABASE_URL}\"}
    },
    {
      \"displayName\":\"backend\",
      \"imageUrl\":\"${OCIR_BASE}/backend:v1.0.0\",
      \"environmentVariables\":{\"DEMO_MODE\":\"false\",\"LLM_PROVIDER\":\"openai\",\"QDRANT_URL\":\"http://127.0.0.1:6333\",\"MCP_SERVER_URL\":\"http://127.0.0.1:8001\",\"DATABASE_URL\":\"${DATABASE_URL}\"}
    },
    {
      \"displayName\":\"frontend\",
      \"imageUrl\":\"${OCIR_BASE}/frontend:v1.0.0\"
    }
  ]"
```

### Option B: OCI Kubernetes Engine (OKE — Production HA)
1. Provision an OKE cluster across 2 Availability Domains with Flexible ARM (`VM.Standard.A1.Flex`) or AMD (`VM.Standard.E4.Flex`) node pools.
2. Deploy **Qdrant** as a `StatefulSet` backed by OCI Block Volume CSI (`oci-bv`, 50 GB).
3. Deploy `mcp-server`, `backend`, and `frontend` as Kubernetes `Deployment`s with HorizontalPodAutoscaler (`minReplicas: 2`, `maxReplicas: 8`, CPU 70%).
4. Expose `/api/` and `/` through an OCI Flexible Load Balancer Ingress with TLS 1.3 and **proxy buffering disabled** for Server-Sent Events (`nginx.ingress.kubernetes.io/proxy-buffering: "off"`).
5. Attach OCI Dynamic Groups + Instance Principals so pods pull secrets from **OCI Vault** without static credentials.

---

## 7. Operational Hardening Checklist
- **SSE Streaming:** Set Load Balancer idle timeout to `300s` and disable response buffering on `/api/chat`.
- **Observability:** Forward container stdout JSON logs to **OCI Logging** and enable **Langfuse** keys for LLM trace auditing.
- **Backups & DR:** Enable automated daily PostgreSQL backups + cross-region Qdrant snapshots to OCI Object Storage.
