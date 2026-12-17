#!/usr/bin/env python3
"""
Main orchestration script for scraping articles and uploading to OpenAI Vector Store.
Handles:
- Scraping support.optisigns.com for new/updated articles
- Delta detection (new, updated, deleted)
- Uploading to OpenAI Vector Store
- Logging and reporting
- Uploading logs to object storage
"""

import os
import sys
import logging
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

try:
    import boto3
    from botocore.config import Config
    from botocore.exceptions import ClientError
    HAS_BOTO3 = True
except ImportError:
    HAS_BOTO3 = False
    Config = None
    ClientError = Exception

# Import scraper and uploader modules
sys.path.insert(0, str(Path(__file__).parent))

from scrape_articles import fetch_articles_from_api, html_to_markdown, sanitize_filename
import upload_to_vector_store as uploader
import shutil

# Load environment variables
load_dotenv()

# Configure logging
def setup_logging():
    """Configure logging for the job."""
    logs_dir = Path(os.getenv("JOB_LOG_DIR", "logs"))
    logs_dir.mkdir(parents=True, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger("optisigns_job")
    logger.setLevel(logging.INFO)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # File handler for last_run.log (overwrite each time)
    last_run_log = logs_dir / "last_run.log"
    last_run_handler = logging.FileHandler(last_run_log, mode='w')  # 'w' = overwrite
    last_run_handler.setLevel(logging.INFO)
    last_run_handler.setFormatter(formatter)
    logger.addHandler(last_run_handler)
    
    # File handler for upload.log (append forever)
    upload_log = logs_dir / "upload.log"
    upload_handler = logging.FileHandler(upload_log, mode='a')  # 'a' = append
    upload_handler.setLevel(logging.INFO)
    upload_handler.setFormatter(formatter)
    logger.addHandler(upload_handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger, last_run_log


def get_s3_client():
    """Initialize S3-compatible client for Cloudflare R2 or DigitalOcean Spaces."""
    logger = logging.getLogger("optisigns_job")

    # --- Cloudflare R2 (S3-compatible object storage) ---
    key = os.getenv("R2_ACCESS_KEY_ID")          # R2 API Token Access Key ID
    secret = os.getenv("R2_SECRET_ACCESS_KEY")   # R2 API Token Secret Access Key
    bucket = os.getenv("R2_BUCKET")              # R2 Bucket name
    account_id = os.getenv("R2_ACCOUNT_ID")      # Cloudflare Account ID
    endpoint = os.getenv("R2_ENDPOINT_URL") or (
        f"https://{account_id}.r2.cloudflarestorage.com" if account_id else None
    )
    region = os.getenv("R2_REGION", "auto")      # Cloudflare R2 uses "auto"
    provider = "Cloudflare R2"

    if all([key, secret, bucket, endpoint]):
        client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint,
            aws_access_key_id=key,
            aws_secret_access_key=secret,
            config=Config(signature_version="s3v4"),
        )
        return client, bucket, provider    

    logger.warning("Object storage credentials not set, skipping")
    return None, None, None


def _get_state_files():
    """Return configured local state file paths."""
    return [
        Path(os.getenv("UPLOAD_HISTORY_FILE", "upload_history.json")),
        Path(os.getenv("VECTOR_STORE_MAPPING_FILE", "vector_store_mapping.json")),
    ]


def _is_not_found_error(exc: Exception) -> bool:
    """Check whether an S3/botocore exception indicates a missing object."""
    if isinstance(exc, ClientError):
        code = str(exc.response.get("Error", {}).get("Code", ""))
        return code in {"404", "NoSuchKey", "NotFound"}
    return "NoSuchKey" in str(exc) or "404" in str(exc)


def download_state_from_storage():
    """Download state files from object storage if they don't exist locally."""
    if not HAS_BOTO3:
        return False

    logger = logging.getLogger("optisigns_job")
    s3, bucket, provider = get_s3_client()
    if not s3:
        return False

    try:
        state_files = _get_state_files()
        downloaded_count = 0

        for local_path in state_files:
            remote_key = local_path.name

            # Skip if file already exists locally
            if local_path.exists():
                logger.info(f"State file already exists locally: {local_path}")
                continue

            local_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                logger.info(f"Downloading {remote_key} from {provider}...")
                s3.download_file(bucket, remote_key, str(local_path))
                logger.info(f"[OK] Downloaded {remote_key} from {provider}")
                downloaded_count += 1
            except Exception as e:
                if _is_not_found_error(e):
                    logger.info(f"State file not found in {provider}: {remote_key} (will create new)")
                else:
                    logger.warning(f"Failed to download {remote_key}: {e}")

        if downloaded_count > 0:
            logger.info(f"Downloaded {downloaded_count} state files from {provider}")
            return True

        return False

    except Exception as e:
        logger.error(f"Failed to download state from {provider}: {e}")
        return False


def upload_state_to_storage():
    """Upload state files to object storage."""
    if not HAS_BOTO3:
        return False

    logger = logging.getLogger("optisigns_job")
    s3, bucket, provider = get_s3_client()
    if not s3:
        return False

    try:
        state_files = _get_state_files()
        uploaded_count = 0

        for local_path in state_files:
            remote_key = local_path.name

            if not local_path.exists():
                logger.warning(f"State file not found locally: {local_path}")
                continue

            try:
                logger.info(f"Uploading {remote_key} to {provider}...")
                s3.upload_file(str(local_path), bucket, remote_key)
                logger.info(f"[OK] Uploaded {remote_key} to {provider}")
                uploaded_count += 1
            except Exception as e:
                logger.warning(f"Failed to upload {remote_key}: {e}")

        if uploaded_count > 0:
            logger.info(f"Uploaded {uploaded_count} state files to {provider}")
            return True

        return False

    except Exception as e:
        logger.error(f"Failed to upload state to {provider}: {e}")
        return False


def upload_logs_to_object_storage(logger, last_run_log):
    """Upload logs to object storage."""
    if not HAS_BOTO3:
        logger.warning("boto3 not installed, skipping log upload")
        return None

    # Ensure logs directory exists
    logs_dir = Path(os.getenv("JOB_LOG_DIR", "logs"))
    logs_dir.mkdir(parents=True, exist_ok=True)
    
    # Check if logs directory has any content
    log_files = list(logs_dir.glob("*.log"))
    if not log_files:
        logger.warning(f"No log files found in {logs_dir}, skipping upload")
        return None

    s3, bucket, provider = get_s3_client()
    if not s3:
        return None

    try:
        
        urls = {}
        
        # Flush all log handlers to ensure logs are written to disk
        for handler in logger.handlers:
            handler.flush()
        
        # Upload last_run.log (overwrite)
        if last_run_log.exists() and last_run_log.stat().st_size > 0:
            logger.info(f"Uploading {last_run_log.name} ({last_run_log.stat().st_size} bytes)")
            s3.upload_file(
                str(last_run_log),
                bucket,
                'last_run.log'
            )
            # Generate signed URL (valid for 7 days)
            last_run_url = s3.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket, 'Key': 'last_run.log'},
                ExpiresIn=7*24*60*60  # 7 days
            )
            
            urls['last_run_url'] = last_run_url
            logger.info(f"[OK] Uploaded last_run.log to object storage")
        else:
            logger.warning(f"last_run.log not found or empty, skipping")
        
        # Upload upload.log as daily.log with APPEND mode
        upload_log = logs_dir / "upload.log"
        if upload_log.exists() and upload_log.stat().st_size > 0:
            logger.info(f"Uploading {upload_log.name} ({upload_log.stat().st_size} bytes) with append mode")
            
            # Try to download existing daily.log from object storage
            existing_content = ""
            temp_daily_log = logs_dir / "temp_daily.log"
            try:
                s3.download_file(bucket, 'daily.log', str(temp_daily_log))
                existing_content = temp_daily_log.read_text(encoding='utf-8')
                temp_daily_log.unlink()
                logger.info(f"Downloaded existing daily.log ({len(existing_content)} bytes)")
            except Exception as e:
                logger.info(f"No existing daily.log found (will create new): {e}")
            
            # Read new content
            new_content = upload_log.read_text(encoding='utf-8')
            
            # Merge: existing + new
            merged_content = existing_content + new_content
            
            # Write merged content to temporary file
            merged_log = logs_dir / "merged_daily.log"
            merged_log.write_text(merged_content, encoding='utf-8')
            
            # Upload merged content
            s3.upload_file(
                str(merged_log),
                bucket,
                'daily.log'
            )
            
            # Clean up temporary file
            merged_log.unlink()
            
            # Generate signed URL (valid for 7 days)
            daily_log_url = s3.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket, 'Key': 'daily.log'},
                ExpiresIn=7*24*60*60  # 7 days (604800 seconds)
            )
            
            urls['daily_log_url'] = daily_log_url
            logger.info(f"[OK] Uploaded daily.log to object storage (total size: {len(merged_content)} bytes)")
        else:
            logger.warning(f"upload.log not found or empty, skipping")
        
        logger.info(f"Successfully uploaded {len(urls)} log files to object storage")
        return urls
    except Exception as e:
        logger.error(f"Failed to upload logs to object storage: {e}", exc_info=True)
        return None
        


def scrape_and_save_articles():
    """Scrape articles from Zendesk and save as markdown."""
    logger = logging.getLogger(__name__)
    
    articles_dir = Path("articles")
    
    # Clean up old articles before scraping (keep directory itself for Docker volume mounts)
    if articles_dir.exists():
        for item in articles_dir.iterdir():
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
        logger.info(f"Cleaned up old articles in: {articles_dir}")
    else:
        articles_dir.mkdir(exist_ok=True)
    logger.info("Starting article scraping...")
    
    # Fetch articles
    articles = fetch_articles_from_api(max_articles=30)
    
    if not articles:
        logger.warning("No articles fetched!")
        return 0
    
    saved_count = 0
    for idx, article in enumerate(articles, 1):
        try:
            article_id = article.get("id")
            title = article.get("title") or article.get("name", f"Article {article_id}")
            body_html = article.get("body", "")
            html_url = article.get("html_url", "")
            created_at = article.get("created_at", "")
            updated_at = article.get("updated_at", "")
            
            # Convert HTML to Markdown
            markdown_body = html_to_markdown(body_html)
            
            # Create filename slug
            slug = sanitize_filename(title)
            if not slug:
                slug = f"article-{article_id}"
            
            # Create frontmatter
            frontmatter = f"""---
title: {title}
article_id: {article_id}
url: {html_url}
created_at: {created_at}
updated_at: {updated_at}
---

# {title}

"""
            
            # Combine content
            full_content = frontmatter + markdown_body
            
            # Save file (overwrite if duplicate slug so newer version wins without bloating vector store)
            output_file = articles_dir / f"{slug}.md"

            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(full_content)
            
            saved_count += 1
            logger.debug(f"Saved: {output_file.name}")
            
        except Exception as e:
            logger.error(f"Error processing article {article.get('id')}: {e}")
            continue
    
    return saved_count


def main():
    """Main job orchestrator."""
    logger, log_file = setup_logging()
    
    # Validate required environment variables
    required_vars = [
        'OPENAI_API_KEY',
        'ZENDESK_API_URL', 
        'ZENDESK_SUPPORT_BASE_URL'
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        logger.error("Please set all required environment variables and try again.")
        return 1
    
    # Log optional configurations
    optional_vars = {
        'VECTOR_STORE_ID': 'Will auto-create if not provided',
        'ASSISTANT_ID': 'Optional for vector store operations',
        # Cloudflare R2 (primary object storage)
        'R2_ACCESS_KEY_ID': 'Logs/state will not be uploaded to Cloudflare R2 unless configured',
        'R2_SECRET_ACCESS_KEY': 'Logs/state will not be uploaded to Cloudflare R2 unless configured',
        'R2_BUCKET': 'Logs/state will not be uploaded to Cloudflare R2 unless configured',
        # DigitalOcean Spaces (legacy / fallback object storage)
        # 'DO_SPACES_KEY': 'DigitalOcean Spaces Access Key',
        # 'DO_SPACES_SECRET': 'DigitalOcean Spaces Secret Key',
        # 'DO_SPACES_BUCKET': 'DigitalOcean Spaces Bucket',
        # 'DO_ENDPOINT_URL': 'Custom DigitalOcean Spaces endpoint URL',
    }
    
    for var, description in optional_vars.items():
        if not os.getenv(var):
            logger.info(f"Optional: {var} not set - {description}")
    
    # Pass logger to uploader module
    uploader.set_logger(logger)
    
    logger.info("=" * 80)
    logger.info("OptiSigns Scraper & Vector Store Upload Job")
    logger.info(f"Started at: {datetime.now().isoformat()}")
    logger.info("=" * 80)
    
    try:
        # Step 1: Download state from object storage (if missing locally)
        logger.info("\n[STEP 1/4] Checking state files...")
        download_state_from_storage()
        
        # Step 2: Scrape articles
        logger.info("\n[STEP 2/4] Scraping articles...")
        scraped_count = scrape_and_save_articles()
        logger.info(f"Scraped {scraped_count} articles")
        
        # Step 3: Upload to Vector Store
        logger.info("\n[STEP 3/4] Uploading to Vector Store...")
        upload_result = uploader.main()
        
        # Step 3.5: Upload state to object storage (after vector store upload)
        logger.info("\n[STEP 3.5/4] Uploading state to object storage...")
        upload_state_to_storage()
        
        # Step 4: Cleanup - Remove articles folder to optimize storage
        logger.info("\n[STEP 4/4] Cleaning up temporary files...")
        articles_dir = Path("articles")
        if articles_dir.exists():
            for item in articles_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            logger.info(f"Cleaned up: {articles_dir} (kept upload_history.json + vector_store_mapping.json for delta detection)")
        
        # Summary (before upload to ensure it's captured)
        logger.info("\n" + "=" * 80)
        logger.info("JOB COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info(f"Articles scraped: {scraped_count}")
        logger.info(f"Files uploaded: {upload_result['uploaded_files']}")
        logger.info(f"Files processed (new + updated): {upload_result['total_chunks']}")
        logger.info(f"New files: {upload_result['new_files']}")
        logger.info(f"Updated files: {upload_result['updated_files']}")
        logger.info(f"Skipped: {upload_result['skipped_files']}")
        logger.info(f"Vector Store ID: {upload_result['vector_store_id']}")
        logger.info("-" * 80)
        
        # Step 5: Upload logs to Object Storage (if configured)
        logger.info("\n[STEP 5/5] Uploading log to Object Storage...")            
        
        
        result = upload_logs_to_object_storage(logger, log_file)
        # Final output with URLs
        logger.info("LOG FILES & ARTIFACTS:")
        logger.info(f"Last run (local): {log_file}")
        logger.info(f"History (local): {upload_result['upload_log']}")
        if result:
            if result.get('last_run_url'):
                logger.info(f"Last run (S3): {result['last_run_url']}")
            if result.get('daily_log_url'):
                logger.info(f"Daily log (S3): {result['daily_log_url']}")
        logger.info("=" * 80)                
        
        return 0
        
    except Exception as e:
        logger.error("=" * 80)
        logger.error("JOB FAILED")
        logger.error("=" * 80)
        logger.error(f"Error: {e}", exc_info=True)
        logger.info(f"Log file: {log_file}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
