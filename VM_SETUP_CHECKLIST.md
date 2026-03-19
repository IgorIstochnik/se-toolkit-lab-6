# VM Setup Checklist

Use this checklist when your VM becomes accessible.

## Prerequisites

- [ ] You can SSH into your VM: `ssh se-toolkit-vm` or `ssh <your-vm-ip>`
- [ ] Your VM has Docker installed and running
- [ ] Your VM has Node.js installed (for Qwen Code API)

---

## Step 1: Set up Qwen Code API on VM

```bash
# Connect to your VM
ssh se-toolkit-vm

# Clone the qwen-code-oai-proxy repository
git clone https://github.com/inno-se-toolkit/qwen-code-oai-proxy ~/qwen-code-oai-proxy

# Enter the directory
cd ~/qwen-code-oai-proxy

# Create the environment file
cp .env.example .env

# Edit the .env file and set your QWEN_API_KEY
nano .env

# Start the Qwen Code API service
docker compose up --build -d

# Verify it's running
docker compose ps

# Test the API locally on the VM
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $(grep QWEN_API_KEY .env | cut -d'=' -f2)" \
  -d '{"model":"qwen3-coder-plus","messages":[{"role":"user","content":"What is 2+2?"}]}' \
  | jq .
```

**Expected output:** A JSON response with `"choices"` containing an answer.

**Note the following values for later:**
- `HOST_PORT` from `.env` (default is usually `8080`)
- `QWEN_API_KEY` from `.env`

---

## Step 2: Deploy Lab Backend on VM

```bash
# Clone your fork (if not already done)
cd ~
git clone https://github.com/IgorIstochnik/se-toolkit-lab-6 ~/se-toolkit-lab-6
cd ~/se-toolkit-lab-6

# Create the environment file
cp .env.docker.example .env.docker.secret

# Edit with the same values as your local .env.docker.secret
nano .env.docker.secret
```

**Required values in `.env.docker.secret`:**
- `AUTOCHECKER_EMAIL` - your university email
- `AUTOCHECKER_PASSWORD` - your GitHub username + Telegram alias
- `LMS_API_KEY` - same as your local file

```bash
# Start the services
docker compose --env-file .env.docker.secret up --build -d

# Verify containers are running
docker compose --env-file .env.docker.secret ps

# Run the ETL pipeline to populate the database
curl -X POST http://localhost:42002/pipeline/sync \
  -H "Authorization: Bearer <your-LMS_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{}'

# Verify data is accessible
curl -s http://localhost:42002/items/ \
  -H "Authorization: Bearer <your-LMS_API_KEY>" \
  | jq '. | length'
```

**Expected output:** A number greater than 0 (number of items in the database).

---

## Step 3: Update Local `.env.agent.secret`

Back on your **local machine**, edit `.env.agent.secret`:

```bash
# On your local machine (not VM)
cd /mnt/c/Git/software-engineering-toolkit/se-toolkit-lab-6
nano .env.agent.secret
```

**Set these values:**

```text
LLM_API_KEY=<your-QWEN_API_KEY-from-VM>
LLM_API_BASE=http://<your-vm-ip>:<HOST_PORT>/v1
LLM_MODEL=qwen3-coder-plus
```

**Example:**
```text
LLM_API_KEY=sk-abc123xyz...
LLM_API_BASE=http://10.93.25.156:8080/v1
LLM_MODEL=qwen3-coder-plus
```

---

## Step 4: Test the Agent Locally

```bash
# On your local machine, test the agent
cd /mnt/c/Git/software-engineering-toolkit/se-toolkit-lab-6
uv run agent.py "What does REST stand for?"
```

**Expected output:**
```json
{"answer": "Representational State Transfer", "tool_calls": []}
```

---

## Step 5: Verify VM Deployment

```bash
# Test backend from your VM
ssh se-toolkit-vm
curl -s http://localhost:42002/docs -o /dev/null && echo "Swagger UI accessible" || echo "Not accessible"

# Test from your local machine (replace with your VM IP)
curl -s http://<your-vm-ip>:42002/docs -o /dev/null && echo "Swagger UI accessible from local" || echo "Not accessible from local"
```

---

## Troubleshooting

### VM SSH Connection Refused

```bash
# Check if VM is running (university VM portal)
# Contact your TA if the VM is down
```

### Docker not running on VM

```bash
# On VM
sudo systemctl start docker
sudo systemctl enable docker
```

### Qwen Code API not accessible from local

```bash
# Check firewall on VM
sudo ufw allow <qwen-api-port>/tcp

# Or check security group (if cloud VM)
```

### Backend not accessible from local

```bash
# On VM, check if Caddy is binding to 0.0.0.0
docker compose --env-file .env.docker.secret ps

# Check .env.docker.secret has CADDY_HOST_ADDRESS=0.0.0.0
```

---

## Completion Checklist

- [ ] Qwen Code API running on VM
- [ ] Lab backend running on VM
- [ ] Database populated with ETL data
- [ ] `.env.agent.secret` configured with VM details
- [ ] Agent works locally: `uv run agent.py "question"`
- [ ] Backend accessible from local machine via HTTP
