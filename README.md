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

This project is designed around **Document / Structure-Aware Chunking** principles at the document-preparation layer, paired with **OpenAI Vector Store `auto` chunking** during ingestion:

- **Document Structure:** Scraped support articles are converted to clean Markdown with YAML frontmatter (`title`, `article_id`, `url`, `created_at`, `updated_at`) and semantic headings (`#`, `##`, `###`) so each article is a self-contained, well-structured document.
- **Vector Store Ingestion:** Each Markdown file is uploaded as a single logical document without overriding `chunking_strategy`, so OpenAI applies its default `auto` strategy (`max_chunk_size_tokens: 800`, `chunk_overlap_tokens: 400`).
- **Why this works as a baseline:** Short-to-medium support articles (< 800 tokens) fit within a single chunk, while longer articles retain context across boundaries via the 400-token overlap.

#### Why Document / Structure-Aware Chunking Is Ideal for This Project

Support documentation has distinct structural characteristics that make **Document / Structure-Aware Chunking** the optimal strategy when scaling to a custom chunking pipeline:

1. **Procedural & Step-by-Step Content:** Articles contain numbered setup instructions, checklists, and configuration tables. Splitting purely by fixed token windows risks cutting a procedure in half or separating prerequisites from steps.
2. **Multi-Section / Multi-Platform Articles:** A single article often covers multiple topics (`## Requirements`, `## Setup on Android Stick`, `## Troubleshooting`). Splitting on Markdown headings (`#`, `##`, `###`) keeps each logical section intact.
3. **Context Preservation via Breadcrumbs:** Prepending the parent hierarchy (`Article > Section > Subsection`) to each chunk prevents "orphan chunks" (e.g., a chunk saying *"Click Save and reboot"* still clearly identifies which feature or device it applies to).
4. **High Signal-to-Noise Ratio:** Cleanly bounded sections reduce irrelevant cross-topic noise in embeddings, improving both retrieval precision and answer accuracy.

#### Sample Chunk Metadata

When scaling beyond OpenAI's managed Vector Store to a custom Vector DB (e.g., Qdrant, pgvector, Pinecone) with Structure-Aware Chunking, each chunk should store structured metadata alongside its embedded text:

```json
{
  "article_id": 123456,
  "title": "How to Configure Wi-Fi on OptiSigns Player",
  "category": "Hardware & Players",
  "zendesk_section": "Android Stick",
  "heading_path": ["Setup", "WPA2 Enterprise"],
  "url": "https://support.optisigns.com/hc/en-us/articles/123456",
  "updated_at": "2026-11-10T08:30:00Z",
  "chunk_index": 2,
  "total_chunks": 5
}
```

**Practical Purpose of Each Field:**
- `article_id` & `url`: Provides exact source attribution and clickable citations in answers.
- `title`: Gives high-level topic context for every chunk, even if the chunk comes from the middle of a long article.
- `category` & `zendesk_section`: Enables hard **pre-filtering** by product area or OS/device before vector similarity runs.
- `heading_path`: Identifies the exact subsection (`H1 > H2 > H3`) for context injection, section-level grouping, and deep linking.
- `updated_at`: Allows prioritizing fresher documentation or filtering out deprecated guides.
- `chunk_index` & `total_chunks`: Allows fetching adjacent chunks (`chunk_index ± 1`) if a retrieved chunk needs surrounding context.

#### Why Two Hierarchy Levels Are Needed (and What Happens Without Them)

1. **External Hierarchy (Zendesk Folder Tree: `category` > `zendesk_section`):**
   - **Why it's needed:** Support portals frequently have nearly identical article titles across different hardware or OS lines (e.g., *"Network Troubleshooting"* or *"Factory Reset"* under `Android Stick`, `Windows Player`, and `Raspberry Pi`), as well as generic titles like *"FAQ"* or *"Known Issues"*.
   - **Without it:** Vector search easily confuses platforms that share similar keywords (Wi-Fi, HDMI, Reboot) and returns instructions for the wrong device, with no metadata field available to filter them out.

2. **Internal Hierarchy (Markdown Heading Tree: `heading_path` — `H1 > H2 > H3`):**
   - **Why it's needed:** Subsections (`### Step 2`, `### Error 403`) rarely repeat the parent feature name. Storing `heading_path` preserves local context, enables merging chunks under the same `H2`, and supports boosting matches found in headings.
   - **Without it:** Mid-article chunks (lists, tables, short notes) become "orphan chunks" detached from their section heading, causing retrieval and LLM generation to mix up steps between different sections (e.g., `## Static IP Setup` vs. `## Factory Reset`).

#### Recommended Retrieval Pipeline (Target Architecture)

For maximum retrieval accuracy at scale in a custom Vector DB, combine chunking with the following retrieval formula:

$$\text{Retrieval Pipeline} = \text{Metadata Pre-filtering} + \text{Hybrid Search (BM25 + Vector)} + \text{Rerank}$$

1. **Metadata Pre-filtering:** Narrow the search space first using `category`, `zendesk_section`, or `updated_at` so platform-specific queries only search relevant docs.
2. **Hybrid Search (BM25 + Vector):**
   - **BM25 (Keyword/Lexical):** Captures exact matches for error codes, model numbers, UI button labels, and technical terms (`WPA2`, `403`, `Android Stick`).
   - **Vector (Semantic):** Captures user intent and paraphrased questions (*"player won't connect to internet"* → *"Wi-Fi troubleshooting"*).
3. **Rerank:** Pass the top candidates (e.g., top 20–50 from Hybrid Search) through a cross-encoder reranker to score true query-chunk relevance and send only the most accurate top-k chunks to the LLM.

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