# Support Docs Agent

Automated scraper and vector store manager for OptiSigns support documentation.

## Setup

Create and activate a virtual environment:
```bash
python -m venv .venv
```
- **Linux/macOS:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\activate
  ```

Install dependencies:
```bash
pip install -r requirements.txt
```

Configure environment variables by creating `.env` file:
```bash
cp .env.example .env
```

Edit `.env` with your credentials:
```
OPENAI_API_KEY=sk-...
ZENDESK_API_URL=https://support.optisigns.com/api/v2/help_center/en-us/articles.json
ZENDESK_SUPPORT_BASE_URL=https://support.optisigns.com
VECTOR_STORE_ID=vs_...
ASSISTANT_ID=asst_...
```

## How to Run Locally

Run the complete scraper and uploader job:
```bash
python main.py
```

Or run individual components:
```bash
python scrape_articles.py              # Only scrape articles
python upload_to_vector_store.py       # Only upload to vector store
```

### Using Docker

Build the Docker image:
```bash
docker build -t support-docs-agent .
```

Run the container locally with your `.env` file:
```bash
docker run --rm --env-file .env support-docs-agent
```


## Chunking Strategy & Vector Store Upload

### Chunking Strategy

This project relies on **OpenAI-managed automatic chunking** when uploading Markdown files to the Vector Store.

Rationale:
- The support articles are already well-structured with semantic Markdown headings (`#`, `##`, `###`).
- OpenAI’s native chunking is optimized for retrieval performance and respects document structure.
- This avoids overfitting chunk sizes or introducing incorrect manual splits that could degrade answer quality.

No manual chunk size or overlap is specified in code. Each Markdown file is uploaded as a single logical document, and OpenAI handles internal segmentation during embedding.

### Files & Chunks Logging

OpenAI’s Vector Store API does **not currently expose**:
- The exact number of chunks generated per file
- The internal chunk boundaries or token counts

Because of this limitation:
- The application logs **file-level operations only** (added, updated, skipped).
- Any attempt to locally estimate chunk counts would be inaccurate and misleading.

The following metrics are reliably logged:
- Number of Markdown files uploaded
- Number of files updated (content hash changed)
- Number of files skipped (no change detected)

This ensures correctness and transparency while respecting API constraints.


## Daily Job Logs

Job execution logs are automatically uploaded to object storage and accessible via signed URLs:

### Local Development
Logs are stored in the `logs/` directory:
- `upload.log` - Detailed upload operations
- `last_run.log` - Last run job-specific execution log

### Production (DigitalOcean App Platform)
Logs are uploaded to object storage with 7-day expiring URLs:

- **Last Run Log**: [View Log](https://db1652b1ea35b6b5893d4aecd0f0d86e.r2.cloudflarestorage.com/support-docs-logs/last_run.log?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=ebec87b2eb4c871bed6bf0f3f652f73c%2F20261217%2Fauto%2Fs3%2Faws4_request&X-Amz-Date=20261217T083319Z&X-Amz-Expires=604800&X-Amz-SignedHeaders=host&X-Amz-Signature=73e80f3ca2abb1605fdfca44b1fc5d5056998c5f35821f4b7f38ab2a6f8855c5)
- **Daily Log**: [View Log](https://db1652b1ea35b6b5893d4aecd0f0d86e.r2.cloudflarestorage.com/support-docs-logs/daily.log?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=ebec87b2eb4c871bed6bf0f3f652f73c%2F20261217%2Fauto%2Fs3%2Faws4_request&X-Amz-Date=20261217T083319Z&X-Amz-Expires=604800&X-Amz-SignedHeaders=host&X-Amz-Signature=e85339bba395afbda2ced5994c96f6e489f077a7a2aa2afde28c820140fb4ee0)

View real-time logs during deployment:
```bash
doctl apps logs --app-id APP_ID --follow
```

The application automatically generates and logs the signed URLs for easy access to historical logs.

## Playground Answer

![Playground Answer](image.png)