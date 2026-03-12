# ModelOp Notification Cleanup Solution

### ***Secure, validated approach to delete "orphaned" notifications.***

---

## Overview

This is a production-ready Python solution for deleting "orphaned" notifications - notifications that are associated with stored models that no longer exist in ModelOp Center.

### The Problem

When stored models are deleted, their associated notifications may not be properly deleted, which results in "orphaned" notifications that are not connected to anything and clutter logs

### The Solution

This toolkit provides:

- **`preflight.py`** — Non-destructive validation capturing the current state before any modifications
- **`delete_notifications.py`** — Deletion script
- **Comprehensive CSV exports** — Enable before/after comparison and audit trail
---

## <img src="https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/folder/default/48px.svg" width="24" height="24" alt="files" /> Repository Structure

```
backfill_auditRecords/
├── .vscode/
│   └── settings.json                         # VS Code terminal .env auto-loading
├── requirements.txt                          # Python dependencies
│
├── preflight.py                              # Non-destructive preflight
├── delete_notifications.py                   # Actual deletion script
│
└── Generated Outputs (after running scripts)
    ├── preflight_storedmodels.csv            # Production StoredModels snapshot
    ├── preflight_notifications.csv           # All notifications
    ├── preflight_orphanednotifications.csv   # Orphaned notifications
    └── deleted_notifications.csv             # Notification ids of all deleted notifications
```

---

## <img src="https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/settings/default/48px.svg" width="24" height="24" alt="config" /> Configuration & Setup

### Prerequisites

- Python 3.7+
- Access to ModelOp Center API
- Valid credentials (bearer/access token)

### Environment Variables

```plaintext
MOC_BASE_URL=https://your-instance.modelop.center
MOC_ACCESS_TOKEN=<oauth2-token>
```
---

## <img src="https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/terminal/default/48px.svg" width="24" height="24" alt="install" /> Installation

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- **requests** ≥ 2.28.0 — HTTP client for API calls
- **pandas** ≥ 1.5.0 — DataFrame and CSV handling

### 2. First Run Setup

```bash
python preflight.py
```
---

## <img src="https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/terminal/default/48px.svg" width="24" height="24" alt="usage" /> Usage & Execution Phases

### Phase 1: Preflight Validation (Non-Destructive)

The preflight script performs **GET-only** operations to capture the current state before any modifications.

```bash
python preflight.py
```

**What it does**:
- Authenticates to ModelOp Center
- Discovers all production StoredModels via `GET /api/storedModels`
- Fetches notifications via `GET /api/notifications` for each model
- Finds all notifications associated with storedModels that no longer exist
- Exports three CSV files for review

**Risk Level**: 🟢 **None** — Only GET requests, no data modifications

**Time**: 15 minutes (depends on number of notifications)

**Output Files**:

| File | Purpose | Key Columns |
|------|---------|-------------|
| `preflight_storedmodels.csv` | Production StoredModels snapshot | storedModelId, storedModelName, modelStage, createdDate, lastModifiedDate |
| `preflight_notifications.csv` | All Notifications | id, storedModelId |
| `preflight_orphanednotifications.csv` | **CRITICAL** — Current AuditRecords state BEFORE backfill | id, storedModelId |

**Next Step**: Review the CSV files to verify correct orphaned notifications and understand current state, then proceed to Phase 3.

---

### Phase 2: Actual Deletion (Destructive)

Once you've reviewed the preflight results and are ready, run the actual deletion:

```bash
python delete_notifications.py
```

**What it does**:
- **Deletes notifications** via `DELETE /model-manage/api/notifications/{id}` ⚠️ **DESTRUCTIVE**
- Exports results CSV for comparison

**Risk Level**: 🟡 **Medium** — DELETE operations modify your ModelOp Center data

**Time**: 5–15 minutes (depends on number of orphaned notifications)

**Output Files**:

| File | Purpose |
|------|---------|
| `deleted_notifications.csv` | Deleted notifications |

---

## <img src="https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/warning/default/48px.svg" width="24" height="24" alt="troubleshoot" /> Troubleshooting Guide

### Authentication Issues


**Error**: `401 Unauthorized` or `Failed to authenticate`
```bash
python preflight.py
# Check access token
```
---

### API Connection Issues

**Error**: `Connection timeout` or `HTTPConnectionPool`
- Verify network connectivity to ModelOp Center instance
- Check base URL is correct
- Verify firewall/proxy settings aren't blocking API calls
- Test connectivity: `ping your-instance.modelop.center`

**Error**: `404 Not Found` on endpoints
- Verify endpoint paths are correct for your environment
- Confirm endpoints exist in your version
- Check API documentation for available endpoints

---

### Windows-Specific Issues

**Error**: `'python' is not recognized as an internal or external command`
```bash
# Use python3 or full path to Python executable
python3 preflight.py
# Or:
C:\Python310\python.exe preflight.py
```
---

## Quick Reference

### Common Commands

```bash
# First time setup
pip install -r requirements.txt
python preflight.py

# Capture current state
python preflight.py

# Execute deletion script (after approval)
python delete_notifications.py

---

## Support & Debugging

**For detailed debugging**, enable Python logging:

1. Edit the script to set logging level to DEBUG:
   ```python
   logging.basicConfig(level=logging.DEBUG)
   ```

2. Run the script and capture full logs:
   ```bash
   python preflight.py > debug_preflight.log 2>&1
   ```

3. Review the detailed logs for specific error information

**For script issues**:
1. Review generated CSV files to understand current state
2. Check the detailed logs (enable DEBUG logging above)
3. Verify API endpoints are accessible and correct
4. Ensure your credentials are valid---

**Last Updated**: March 12, 2026  
**Version**: 1.0 — Production Ready  

