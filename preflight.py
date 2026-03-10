#!/usr/bin/env python3
"""
Preflight Checks for Notification Cleanup

This script conducts a preflight check before running the actual notification cleanup process:

Step 1: Load Configuration
    - Read authentication credentials from .env file
    - Establish authenticated session to ModelOp Center

Step 2: Discover StoredModels
    - GET /api/storedModels/search/findProductionUseCases
    - Capture all StoredModels

Step 3: Discover Notifications
    - GET /api/notifications
    - Capture all notifications

Step 4: Identify "Orphaned" Notifications (notifications without a valid StoredModel)
    - Return all notifications with a StoredModel that is not in the StoredModels list

Output CSVs:
    - preflight_storedmodels.csv            (StoredModels listing)
    - preflight_notifications.csv           (All Notifications listing)
    - preflight_orphanednotifications.csv   (Orphaned Notifications)

These CSVs can be compared against the post-backfill state to verify the operations.
"""

import json
import logging
import os
import re
import time
from typing import Dict, List, Optional

import pandas as pd
import requests
from dotenv import load_dotenv


# ==========================================
# CONFIGURATION & AUTHENTICATION
# ==========================================

load_dotenv(override=False)

# MOC_BASE_URL = os.getenv("MOC_BASE_URL", "").strip()
# MOC_USERNAME = os.getenv("MOC_USERNAME", "").strip()
# MOC_PASSWORD = os.getenv("MOC_PASSWORD", "").strip()
# MOC_ACCESS_TOKEN = os.getenv("MOC_ACCESS_TOKEN", "").strip()
# MOC_ACCESS_TOKEN_TIMESTAMP = os.getenv("MOC_ACCESS_TOKEN_TIMESTAMP", "0").strip()
# MOC_TOKEN_REFRESH_INTERVAL_MINUTES = int(os.getenv("MOC_TOKEN_REFRESH_INTERVAL_MINUTES", "30"))

MOC_BASE_URL = "https://mocaasin.modelop.center".strip()
MOC_USERNAME = "admin@modelop.com".strip()
MOC_PASSWORD = "opendatagroup".strip()
MOC_ACCESS_TOKEN = "eyJraWQiOiJPRFBrTUl0TlwvVk00d2YwUFZzWkQxZmlVY3ZxWWs1Z29PT1RvRHlGNWNkOD0iLCJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJlZjllNGJiMC1kMTJmLTRmMTEtODFjYS02OTI2NGNkMGM0ZTkiLCJjb2duaXRvOmdyb3VwcyI6WyJtb2RlbG9wIiwiYWRtaW4iXSwiaXNzIjoiaHR0cHM6XC9cL2NvZ25pdG8taWRwLnVzLWVhc3QtMS5hbWF6b25hd3MuY29tXC91cy1lYXN0LTFfVE1jVktZNjd6IiwiY2xpZW50X2lkIjoiN2dkNTcwY2pycW0ydXBiZzdqOHAxdnQxdmgiLCJvcmlnaW5fanRpIjoiOTlhNDBkOTEtMmNiNS00YTJjLTk2OWQtMzIwODA0MWRlNjcxIiwiZXZlbnRfaWQiOiJhNDhiZmQ3Yy0xZDZhLTRmMjYtYTYzZS1mM2E3ZTk4MDA5YzIiLCJ0b2tlbl91c2UiOiJhY2Nlc3MiLCJzY29wZSI6ImF3cy5jb2duaXRvLnNpZ25pbi51c2VyLmFkbWluIiwiYXV0aF90aW1lIjoxNzczMTY5NzM3LCJleHAiOjE3NzMxOTg1MzcsImlhdCI6MTc3MzE2OTczNywianRpIjoiNTU1ODczZjktNTZmZS00NzE5LTg4ZGEtNGYxNjQzYzBjMDk0IiwidXNlcm5hbWUiOiJhZG1pbi11c2VyIn0.LtJ8quxRspM7i2uv9CmnDWsww6PcA6ZFTd-3bZOTE_KY7iunTV7tCqAy8jYDbq6TqyTqQghTSIRjn0TuPbR79dAgH1E-zP3kERNUAztyLnB75UYcDzm1PsjtGkVB21Tyj3UaBGUQAmkSKxKqwfJCKfpJFOqVknWGK_9rZMoZeLL8haWG9X_GjeroR_rik8K49cDEs5AUrplyTVS3D4_H2ccp-PNwggzSBFDNNegetOnJtJKyblwQ8dArkPvSgRUhbHZvSZeFeHLlki9A8FUpQEzvgkcVvaHsZdngY_8k5CCyH1aV4eGrYLebQ6Nxh-aMAnczKz1CO0bpOdz6wVBhrA".strip()
MOC_ACCESS_TOKEN_TIMESTAMP = os.getenv("MOC_ACCESS_TOKEN_TIMESTAMP", "0").strip()
MOC_TOKEN_REFRESH_INTERVAL_MINUTES = int(os.getenv("MOC_TOKEN_REFRESH_INTERVAL_MINUTES", "30"))


# If any required configuration is missing, prompt the user
if not MOC_BASE_URL:
    MOC_BASE_URL = input("Enter ModelOp Center base URL (e.g., https://your-instance.modelop.center): ").strip()
if not MOC_USERNAME:
    MOC_USERNAME = input("Enter your ModelOp Center username: ").strip()
if not MOC_PASSWORD:
    MOC_PASSWORD = input("Enter your ModelOp Center password: ").strip()


# Get path to .env file
ENV_FILE_PATH = os.path.join(os.path.dirname(__file__), ".env")

# HTTP Configuration
VERIFY_SSL = True
HTTP_TIMEOUT = 30
PAGE_SIZE = 200

# Output CSV paths
PREFLIGHT_STOREDMODELS_CSV = "preflight_storedmodels.csv"
PREFLIGHT_NOTIFICATIONS_CSV = "preflight_notifications.csv"
PREFLIGHT_ORPHANS_CSV = "preflight_orphanednotifications.csv"

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("preflight_audit_check")


# ==========================================
# AUTHENTICATION & ENV FILE MANAGEMENT
# ==========================================

def authenticate_and_get_token(base_url: str, username: str, password: str) -> str:
    """Authenticate and retrieve OAuth2 token from /gocli/token endpoint."""
    token_url = f"{base_url}/gocli/token"
    payload = {"username": username, "password": password}
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    logger.info("Authenticating to ModelOp Center at %s...", base_url)
    try:
        response = requests.post(token_url, data=payload, headers=headers, timeout=HTTP_TIMEOUT, verify=VERIFY_SSL)
        response.raise_for_status()

        access_token = response.text.strip()
        logger.debug("Received token from authentication endpoint.")

        # Handle JSON response if applicable
        if "{" in access_token:
            try:
                token_data = json.loads(access_token)
                access_token = token_data.get("access_token", access_token)
            except json.JSONDecodeError:
                pass

        if not access_token:
            raise ValueError("Could not extract access token from authentication response.")

        logger.info("Successfully authenticated to ModelOp Center.")
        return access_token
    except requests.RequestException as exc:
        logger.error("Authentication failed: %s", exc)
        raise


def save_token_to_env(access_token: str, env_file: str = ENV_FILE_PATH) -> None:
    """Save access token and current timestamp to .env file."""
    current_timestamp = str(int(time.time()))
    
    try:
        # Read existing .env file
        if os.path.exists(env_file):
            with open(env_file, "r") as f:
                content = f.read()
        else:
            content = ""
        
        # Update or add MOC_ACCESS_TOKEN
        if "MOC_ACCESS_TOKEN=" in content:
            content = re.sub(r'MOC_ACCESS_TOKEN=.*', f'MOC_ACCESS_TOKEN={access_token}', content)
        else:
            content += f"\nMOC_ACCESS_TOKEN={access_token}"
        
        # Update or add MOC_ACCESS_TOKEN_TIMESTAMP
        if "MOC_ACCESS_TOKEN_TIMESTAMP=" in content:
            content = re.sub(r'MOC_ACCESS_TOKEN_TIMESTAMP=.*', f'MOC_ACCESS_TOKEN_TIMESTAMP={current_timestamp}', content)
        else:
            content += f"\nMOC_ACCESS_TOKEN_TIMESTAMP={current_timestamp}"
        
        # Write back to .env file
        with open(env_file, "w") as f:
            f.write(content)
        
        logger.info("Token and timestamp saved to %s", env_file)
    except Exception as exc:
        logger.error("Failed to save token to .env file: %s", exc)


def is_token_stale(token_timestamp_str: str, refresh_interval_minutes: int = MOC_TOKEN_REFRESH_INTERVAL_MINUTES) -> bool:
    """Check if token is stale (older than refresh_interval_minutes)."""
    try:
        token_timestamp = int(token_timestamp_str)
        current_timestamp = int(time.time())
        age_seconds = current_timestamp - token_timestamp
        age_minutes = age_seconds / 60
        
        is_stale = age_minutes > refresh_interval_minutes
        if is_stale:
            logger.info("Token is stale (%.1f minutes old, refresh interval: %d minutes).", age_minutes, refresh_interval_minutes)
        else:
            logger.info("Token is fresh (%.1f minutes old).", age_minutes)
        
        return is_stale
    except (ValueError, TypeError) as exc:
        logger.warning("Could not parse token timestamp '%s': %s. Treating as stale.", token_timestamp_str, exc)
        return True


def normalize_access_token(raw_token: str) -> str:
    """Normalize access token (handle both raw string and JSON formats)."""
    raw_token = (raw_token or "").strip()
    if not raw_token:
        raise ValueError("Access token is empty. Please configure MOC_ACCESS_TOKEN.")

    if raw_token.startswith("{") and "access_token" in raw_token:
        try:
            parsed = json.loads(raw_token)
            token = parsed.get("access_token")
            if not token:
                raise ValueError("JSON token string does not contain 'access_token' key.")
            return token
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse MOC_ACCESS_TOKEN as JSON: {exc}") from exc

    return raw_token


def create_authenticated_session(base_url: str, access_token: str) -> requests.Session:
    """Create authenticated HTTP session."""
    token = normalize_access_token(access_token)
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
    )
    session.verify = VERIFY_SSL
    logger.info("Authenticated HTTP session created.")
    return session


# ==========================================
# STEP 2: DISCOVER STOREDMODELS
# ==========================================

def discover_storedmodels(base_url: str, session: requests.Session) -> List[Dict]:
    """
    Step 2: Call GET model-manage/api/storedModels
    to retrieve all StoredModels.
    """
    logger.info("Step 2 — Discovering StoredModels...")
    stored_models: List[Dict] = []
    page = 0

    while True:
        url = f"{base_url}/model-manage/api/storedModels"
        params = {"page": page, "size": PAGE_SIZE}
        logger.debug("Requesting stored models page=%s", page)

        resp = session.get(url, params=params, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        body = resp.json()
        batch = body.get("_embedded", {}).get("storedModels", [])

        if not batch:
            logger.debug("No more StoredModels in this page.")
            break

        stored_models.extend(batch)
        page_info = body.get("page", {})
        total_pages = page_info.get("totalPages")

        if total_pages is not None and page >= total_pages - 1:
            logger.debug("Reached last page of StoredModels.")
            break

        page += 1

    logger.info("Discovered %d StoredModels.", len(stored_models))
    return stored_models


# ==========================================
# STEP 3: DISCOVER NOTIFICATIONS
# ==========================================

def discover_notifications(base_url: str, session: requests.Session) -> List[Dict]:
    """
    Step 2: Call GET model-manage/api/notifications
    to retrieve all notifications.
    """
    logger.info("Step 2 — Discovering notifications...")
    notifications: List[Dict] = []
    page = 0

    while True:
        url = f"{base_url}/model-manage/api/notifications"
        params = {"page": page, "size": PAGE_SIZE}
        logger.debug("Requesting notifications page=%s", page)

        resp = session.get(url, params=params, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        body = resp.json()
        batch = body.get("_embedded", {}).get("notifications", [])

        if not batch:
            logger.debug("No more notifications on this page.")
            break

        notifications.extend(batch)
        page_info = body.get("page", {})
        total_pages = page_info.get("totalPages")

        if total_pages is not None and page >= total_pages - 1:
            logger.debug("Reached last page of notifications.")
            break

        page += 1

    logger.info("Discovered %d Notifications.", len(notifications))
    return notifications


# ==========================================
# STEP 4: IDENTIFY ORPHANED NOTIFICATIONS
# ==========================================

def find_orphans(notifications: List[Dict], validStoredModels: List[str]) -> List[Dict]:
    """
    Step 4: Find all notifications that do not have a valid stored model associated.
    """
    logger.debug("Finding orphaned notifications.  Total notifications: %d", len(notifications))

    orphan_notifications: List[Dict] = []

    orphan_notifications = [notification for notification in notifications if notification.get("storedModelId", validStoredModels[0]) not in validStoredModels]
    logger.debug("Found %d orphaned notifications out of %d total notifications.", len(orphan_notifications), len(notifications))
    return orphan_notifications


# ==========================================
# DATA PROCESSING & CSV EXPORT
# ==========================================

def process_and_export_storedmodels(stored_models: List[Dict], csv_path: str) -> pd.DataFrame:
    """Process StoredModels and export to CSV."""
    logger.info("Processing StoredModels data...")
    rows: List[Dict] = []

    for sm in stored_models:
        meta = sm.get("modelMetaData", {}) or {}
        rows.append(
            {
                "storedModelId": sm.get("id"),
                "storedModelName": meta.get("name", sm.get("id")),
                "group": sm.get("group", "UNKNOWN_GROUP"),
                "modelStage": meta.get("modelStage"),
                "createdDate": sm.get("createdDate"),
                "lastModifiedDate": sm.get("lastModifiedDate"),
                "createdBy": sm.get("createdBy"),
                "lastModifiedBy": sm.get("lastModifiedBy"),
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(csv_path, index=False)
    logger.info("Exported %d StoredModels to %s", len(df), csv_path)
    return df


def process_and_export_notifications(
    notifications: List[Dict], csv_path: str ) -> pd.DataFrame:
    """Process notifications data and export to CSV."""
    logger.info("Processing notifications...")
   
    df = pd.DataFrame(notifications)
    df.to_csv(csv_path, index=False)
    logger.info("Exported %d notifications to %s", len(df), csv_path)
    return df

# ==========================================
# MAIN ORCHESTRATION
# ==========================================

def main() -> None:
    """
    Execute preflight checks before running the backfill operation.

    Process:
    --------
    1. Authenticate to MOC 3.4 (with token refresh if stale)
    2. Discover StoredModels
    3. Discover Notifications
    4. Identify orphaned notifications
    5. Export all data to CSV files

    Output CSVs:
        - preflight_storedmodels.csv            (StoredModels listing)
        - preflight_notifications.csv           (All Notifications listing)
        - preflight_orphanednotifications.csv   (Orphaned Notifications)
    """
    global MOC_ACCESS_TOKEN

    # Step 0: Handle authentication and token refresh
    token_needs_refresh = False
    
    if not MOC_ACCESS_TOKEN:
        logger.info("No access token found. Authenticating with username/password...")
        token_needs_refresh = True
    elif is_token_stale(MOC_ACCESS_TOKEN_TIMESTAMP, MOC_TOKEN_REFRESH_INTERVAL_MINUTES):
        logger.info("Access token is stale. Refreshing...")
        token_needs_refresh = True
    else:
        logger.info("Access token loaded from environment and is fresh.")
    
    if token_needs_refresh:
        try:
            MOC_ACCESS_TOKEN = authenticate_and_get_token(MOC_BASE_URL, MOC_USERNAME, MOC_PASSWORD)
            save_token_to_env(MOC_ACCESS_TOKEN)
            logger.info("New token obtained and saved to .env.")
            # Reload .env to get updated token timestamp
            load_dotenv(ENV_FILE_PATH, override=True)
        except Exception as exc:
            logger.error("Failed to authenticate: %s", exc)
            return

    # Create authenticated session
    logger.info("Creating authenticated session to %s...", MOC_BASE_URL)
    session = create_authenticated_session(MOC_BASE_URL, MOC_ACCESS_TOKEN)

    # Step 2: Discover StoredModels
    stored_models = discover_storedmodels(MOC_BASE_URL, session)
    if not stored_models:
        logger.error("No StoredModels discovered. Aborting.")
        return

    # Create list of StoredModel IDs
    stored_model_ids = [stored_model.get("id") for stored_model in stored_models]

    # Export StoredModels
    df_storedmodels = process_and_export_storedmodels(stored_models, PREFLIGHT_STOREDMODELS_CSV)

    # Step 3: Discover Notifications
    notifications = discover_notifications(MOC_BASE_URL, session)
    if not notifications:
        logger.error("No notifications discovered. Aborting.")

    # Export Notifications
    df_notifications = process_and_export_notifications(notifications, PREFLIGHT_NOTIFICATIONS_CSV)

    # Step 4: Find Orphaned Notifications
    orphan_notifications = find_orphans(notifications, stored_model_ids)
    
    # Export Orphaned Notifications
    df_orphanednotifications = process_and_export_notifications(orphan_notifications, PREFLIGHT_ORPHANS_CSV)

    # Summary
    logger.info("=" * 80)
    logger.info("PREFLIGHT CHECK COMPLETED SUCCESSFULLY")
    logger.info("=" * 80)
    logger.info("Exported files:")
    logger.info("  1. %s (%d StoredModels)", PREFLIGHT_STOREDMODELS_CSV, len(df_storedmodels))
    logger.info("  2. %s (%d Notifications)", PREFLIGHT_NOTIFICATIONS_CSV, len(df_notifications))
    logger.info("  3. %s (%d Orphaned Notifications)", PREFLIGHT_ORPHANS_CSV, len(df_orphanednotifications))
    logger.info("=" * 80)
    logger.info("Next steps:")
    logger.info("  1. Review the exported CSV files to understand current state")
    logger.info("  2. Run: python delete_orphaned_notifications.py")
    logger.info("  3. Compare %s with final_orphaned_notifications.csv", PREFLIGHT_ORPHANS_CSV)
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
