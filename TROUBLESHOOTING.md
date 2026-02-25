# 🛠️ Odoo Custom Module Troubleshooting Guide

> **Version:** Odoo 17 (Docker)  
> **Last Updated:** 2026-02-25  
> **Purpose:** Step-by-step guide to diagnose and fix custom modules not appearing in Odoo Apps.

---

## Table of Contents

1. [Quick Checklist](#1-quick-checklist)
2. [Problem: Module Not Visible in Apps](#2-problem-module-not-visible-in-apps)
3. [Check 1: Docker Volume Mapping](#3-check-1-docker-volume-mapping-most-common)
4. [Check 2: Module File Structure](#4-check-2-module-file-structure)
5. [Check 3: `__manifest__.py` Validation](#5-check-3-__manifest__py-validation)
6. [Check 4: `__init__.py` Import Chain](#6-check-4-__init__py-import-chain)
7. [Check 5: `odoo.conf` Addons Path](#7-check-5-odooconf-addons-path)
8. [Check 6: Odoo Apps List Update](#8-check-6-odoo-apps-list-update)
9. [Check 7: Docker Container & Logs](#9-check-7-docker-container--logs)
10. [Check 8: File Permissions](#10-check-8-file-permissions)
11. [Check 9: Python Syntax Errors](#11-check-9-python-syntax-errors)
12. [Check 10: Dependencies Not Installed](#12-check-10-dependencies-not-installed)
13. [Common Errors & Solutions](#13-common-errors--solutions)
14. [Nuclear Option: Full Reset](#14-nuclear-option-full-reset)

---

## 1. Quick Checklist

Before diving into detailed checks, verify these essentials:

- [ ] Module folder is **inside** the addons directory (not mapped directly as the addons path)
- [ ] `__manifest__.py` exists and has valid Python dict syntax
- [ ] `__init__.py` exists at the module root and in each sub-package
- [ ] `odoo.conf` has the correct `addons_path`
- [ ] Docker volume correctly maps the addons folder
- [ ] Docker containers have been **restarted** after changes
- [ ] "Update Apps List" has been executed in Odoo (requires Developer Mode)
- [ ] The "Apps" filter has been removed when searching

---

## 2. Problem: Module Not Visible in Apps

**Symptoms:**
- Your custom module doesn't appear in the Odoo Apps list
- Searching for the module name returns no results
- Module folder exists on disk but Odoo doesn't recognize it

**Root Causes (in order of frequency):**
1. ❌ Incorrect Docker volume mapping (module at wrong directory level)
2. ❌ Missing or invalid `__manifest__.py`
3. ❌ Apps list not updated after adding the module
4. ❌ Wrong `addons_path` in `odoo.conf`
5. ❌ Python syntax errors preventing module loading
6. ❌ Missing dependencies

---

## 3. Check 1: Docker Volume Mapping (MOST COMMON)

### ❌ The Wrong Way

```yaml
# docker-compose.yml — WRONG!
volumes:
  - ./my_module:/mnt/extra-addons
```

This maps the **contents** of `my_module` directly into `/mnt/extra-addons/`, producing:
```
/mnt/extra-addons/__manifest__.py    ← Odoo ignores this!
/mnt/extra-addons/__init__.py
/mnt/extra-addons/models/
```

Odoo scans the addons path for **subdirectories** that contain `__manifest__.py`. It does NOT check the addons path root itself.

### ✅ The Correct Way

```yaml
# docker-compose.yml — CORRECT!
volumes:
  - ./addons:/mnt/extra-addons
```

With your module inside `./addons/my_module/`, this produces:
```
/mnt/extra-addons/my_module/__manifest__.py   ✅ Odoo finds this!
/mnt/extra-addons/my_module/__init__.py
/mnt/extra-addons/my_module/models/
```

### How to Verify

```bash
# Check the structure inside the container
docker exec <container_name> ls -la /mnt/extra-addons/

# Expected output: subdirectories (your modules)
# drwxrwxrwx 1 root root 4096 ... customer_retention

# NOT expected: raw files like __manifest__.py directly here
```

### How to Fix

```bash
# 1. Create an addons parent directory
mkdir addons

# 2. Move your module inside it
mv my_module addons/my_module

# 3. Update docker-compose.yml volume mapping
#    Change: ./my_module:/mnt/extra-addons
#    To:     ./addons:/mnt/extra-addons

# 4. Restart containers
docker-compose down && docker-compose up -d
```

---

## 4. Check 2: Module File Structure

A valid Odoo module requires this **minimum** structure:

```
addons/
└── my_module/
    ├── __init__.py          ← REQUIRED: Python package marker
    ├── __manifest__.py      ← REQUIRED: Module metadata (Odoo 10+)
    ├── models/
    │   ├── __init__.py      ← REQUIRED: Import models
    │   └── my_model.py
    ├── views/
    │   └── my_views.xml
    └── security/
        └── ir.model.access.csv  ← Recommended: Access control
```

### How to Verify

```bash
# Inside the container
docker exec <container_name> find /mnt/extra-addons/my_module -type f

# Check for the two mandatory files
docker exec <container_name> test -f /mnt/extra-addons/my_module/__manifest__.py && echo "OK" || echo "MISSING"
docker exec <container_name> test -f /mnt/extra-addons/my_module/__init__.py && echo "OK" || echo "MISSING"
```

### Common Mistakes
- Using `__openerp__.py` instead of `__manifest__.py` (Odoo 10+ requires `__manifest__.py`)
- Missing `__init__.py` in subdirectories like `models/`, `views/`, etc.
- Typo in filename: `__manifest.py__` vs `__manifest__.py`

---

## 5. Check 3: `__manifest__.py` Validation

### Valid Example

```python
{
    'name': 'Customer Retention',
    'version': '17.0.1.0.0',
    'category': 'Sales',
    'summary': 'Customer retention scoring module',
    'description': """
        Track and manage customer retention scores.
    """,
    'author': 'Your Company',
    'depends': ['base', 'contacts'],
    'data': [
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
```

### Key Fields to Check

| Field | Required | Notes |
|-------|----------|-------|
| `name` | ✅ Yes | Display name in Apps |
| `version` | ✅ Yes | Use `17.0.x.x.x` format for Odoo 17 |
| `depends` | ✅ Yes | At minimum `['base']` |
| `installable` | ✅ Yes | **Must be `True`** — if `False`, the module is hidden |
| `application` | No | Set to `True` to show as a main app |
| `data` | No | List of XML/CSV files to load |
| `license` | Recommended | e.g., `'LGPL-3'` |

### How to Validate Syntax

```bash
# Quick syntax check from the container
docker exec <container_name> python3 -c "
with open('/mnt/extra-addons/my_module/__manifest__.py') as f:
    manifest = eval(f.read())
    print('Name:', manifest.get('name'))
    print('Installable:', manifest.get('installable', True))
    print('Depends:', manifest.get('depends'))
"
```

### Common Mistakes
- `installable` set to `False` (module won't show up at all)
- Trailing commas causing syntax errors
- Using single quotes inconsistently
- Referencing data files that don't exist

---

## 6. Check 4: `__init__.py` Import Chain

Every Python sub-package in your module needs its own `__init__.py`:

### Root `__init__.py`
```python
from . import models
# from . import controllers  # if you have controllers
# from . import wizards       # if you have wizards
```

### `models/__init__.py`
```python
from . import res_partner
# from . import other_model
```

### How to Verify

```bash
# Check all __init__.py files
docker exec <container_name> find /mnt/extra-addons/my_module -name "__init__.py" -exec echo "=== {} ===" \; -exec cat {} \;
```

### Common Mistakes
- Forgetting to import a new model file in `models/__init__.py`
- Circular imports between model files
- Importing a module that doesn't exist

---

## 7. Check 5: `odoo.conf` Addons Path

The `addons_path` in your Odoo configuration must include your custom addons directory.

### Correct Configuration

```ini
[options]
addons_path = /mnt/extra-addons
data_dir = /var/lib/odoo
```

> **Note:** In the official Odoo Docker image, the default addons paths (`/usr/lib/python3/dist-packages/odoo/addons` and `/var/lib/odoo/addons/17.0`) are **automatically prepended** by the entrypoint script. You only need to add your custom path.

### How to Verify

```bash
# Check the effective addons path from logs
docker-compose logs web 2>&1 | grep "addons paths"

# Expected output like:
# INFO ? odoo: addons paths: ['/usr/lib/python3/dist-packages/odoo/addons', '/var/lib/odoo/addons/17.0', '/mnt/extra-addons']
```

### Common Mistakes
- Typo in the path (e.g., `/mnt/extra-addon` without the `s`)
- Path doesn't match the Docker volume mount target
- Multiple `addons_path` lines (only the last one is used)

---

## 8. Check 6: Odoo Apps List Update

After adding a new module, you **must** update the apps list in Odoo:

### Steps:

1. **Activate Developer Mode:**
   - Go to `Settings` → scroll to the bottom → click **"Activate the developer mode"**
   - Or navigate directly to: `http://localhost:8069/web?debug=1`

2. **Update Apps List:**
   - Go to `Apps` menu
   - Click the **☰ (hamburger menu)** or **"Update Apps List"** button
   - Confirm the update

3. **Search Correctly:**
   - In the Apps search bar, **remove the default "Apps" filter** by clicking the ✕ on the tag
   - Type your module name (e.g., "Customer Retention")
   - Press Enter

### Common Mistakes
- Not activating Developer Mode (the "Update Apps List" option is hidden without it)
- Searching with the "Apps" filter still active (which may hide modules not marked as `application: True`)
- Not clicking "Update Apps List" after adding the module files

---

## 9. Check 7: Docker Container & Logs

### Restart Containers

```bash
# Full restart (recommended after changes)
docker-compose down && docker-compose up -d

# Or just restart the web service
docker-compose restart web
```

### Check Logs for Errors

```bash
# View last 100 lines of Odoo logs
docker-compose logs web --tail 100

# Filter for errors
docker-compose logs web 2>&1 | findstr "ERROR CRITICAL WARNING"

# Filter for your module
docker-compose logs web 2>&1 | findstr "my_module"
```

### Verify Container is Running

```bash
docker-compose ps

# Expected:
# NAME                    STATUS
# odoo-docker-web-1       Up
# odoo-docker-db-1        Up
```

---

## 10. Check 8: File Permissions

### How to Check

```bash
docker exec <container_name> ls -la /mnt/extra-addons/my_module/
```

### Fix Permissions (if needed)

```bash
# From outside the container
docker exec <container_name> chmod -R 755 /mnt/extra-addons/my_module/
```

> **Note on Windows + Docker:** Windows-hosted Docker volumes typically map with full permissions (`rwxrwxrwx`), so this is rarely an issue.

---

## 11. Check 9: Python Syntax Errors

A syntax error in any Python file will prevent the module from loading.

### How to Check

```bash
# Check all Python files for syntax errors
docker exec <container_name> python3 -m py_compile /mnt/extra-addons/my_module/__init__.py
docker exec <container_name> python3 -m py_compile /mnt/extra-addons/my_module/__manifest__.py
docker exec <container_name> python3 -m py_compile /mnt/extra-addons/my_module/models/res_partner.py
```

If there's a syntax error, the command will print the error details.

### How to Check All at Once

```bash
docker exec <container_name> find /mnt/extra-addons/my_module -name "*.py" -exec python3 -m py_compile {} +
```

---

## 12. Check 10: Dependencies Not Installed

If your `__manifest__.py` lists dependencies that aren't installed, the module may fail to load.

### Check Dependencies

```python
# In __manifest__.py
'depends': ['base', 'contacts', 'sale', 'crm', 'account'],
```

Each module in the `depends` list must be either:
- A built-in Odoo module (most common ones like `base`, `sale`, `crm`, `account` are included)
- Another custom module already present in the addons path

### How to Verify

```bash
# Check which standard modules are available
docker exec <container_name> python3 -c "
import os
addons_path = '/usr/lib/python3/dist-packages/odoo/addons'
modules = [d for d in os.listdir(addons_path) if os.path.isdir(os.path.join(addons_path, d))]
deps = ['base', 'contacts', 'sale', 'crm', 'account']
for dep in deps:
    status = '✅' if dep in modules else '❌'
    print(f'{status} {dep}')
"
```

### Common Mistakes
- Depending on an OCA module that isn't installed
- Typo in dependency name (e.g., `'contact'` instead of `'contacts'`)
- Circular dependencies between custom modules

---

## 13. Common Errors & Solutions

### Error: "Module not found"

| Cause | Solution |
|-------|----------|
| Volume mapping wrong | See [Check 1](#3-check-1-docker-volume-mapping-most-common) |
| Module not in addons path | Verify `odoo.conf` addons_path |
| Apps list not updated | Update Apps List in Odoo (Developer Mode) |

### Error: "Invalid module __manifest__.py"

| Cause | Solution |
|-------|----------|
| Python syntax error | Run `py_compile` check |
| Missing required fields | Add `name`, `depends`, `installable` |
| Wrong data type | Ensure values are correct types (lists, strings, bools) |

### Error: "Module dependency not found"

| Cause | Solution |
|-------|----------|
| Dependency not installed | Install the required module first |
| Typo in dependency name | Check exact module technical names |
| Dependency not in addons path | Add dependency module to your addons directory |

### Error: "Access Denied" or "Access Control" errors

| Cause | Solution |
|-------|----------|
| Missing `ir.model.access.csv` | Create access rules for your custom models |
| Wrong group references | Verify group XML IDs exist |
| CSV format error | Check column headers and formatting |

---

## 14. Nuclear Option: Full Reset

If nothing else works, do a complete reset:

```bash
# 1. Stop everything
docker-compose down

# 2. Remove volumes (⚠️ THIS DELETES ALL ODOO DATA)
docker-compose down -v

# 3. Verify your module structure is correct
#    (follow all checks above)

# 4. Restart fresh
docker-compose up -d

# 5. Wait for Odoo to initialize (first boot takes longer)
#    Watch logs: docker-compose logs -f web

# 6. Access Odoo at http://localhost:8069
# 7. Set up the database
# 8. Activate Developer Mode
# 9. Update Apps List
# 10. Search for your module
```

---

## 📝 Project Structure Reference

Here is the recommended project structure for Odoo Docker development:

```
odoo-docker/
├── docker-compose.yml
├── config/
│   └── odoo.conf
├── addons/                          ← All custom modules go here
│   ├── customer_retention/          ← Module 1
│   │   ├── __init__.py
│   │   ├── __manifest__.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── res_partner.py
│   │   ├── views/
│   │   │   └── res_partner_views.xml
│   │   └── security/
│   │       └── ir.model.access.csv
│   └── another_module/              ← Module 2
│       ├── __init__.py
│       ├── __manifest__.py
│       └── ...
└── TROUBLESHOOTING.md               ← This file
```

### `docker-compose.yml` Template

```yaml
services:
  web:
    image: odoo:17
    depends_on:
      - db
    ports:
      - "8069:8069"
    volumes:
      - odoo-web-data:/var/lib/odoo
      - ./config:/etc/odoo
      - ./addons:/mnt/extra-addons    # ← Maps ALL modules at once
    environment:
      - HOST=db
      - USER=odoo
      - PASSWORD=odoo

  db:
    image: postgres:15
    environment:
      - POSTGRES_DB=postgres
      - POSTGRES_USER=odoo
      - POSTGRES_PASSWORD=odoo
    volumes:
      - odoo-db-data:/var/lib/postgresql/data

volumes:
  odoo-web-data:
  odoo-db-data:
```

---

## 🔗 Useful Commands Cheat Sheet

```bash
# Restart Odoo
docker-compose restart web

# View logs in real-time
docker-compose logs -f web

# Open a shell inside the container
docker exec -it <container_name> bash

# List detected modules
docker exec <container_name> python3 -c "
import os
path = '/mnt/extra-addons'
mods = [d for d in os.listdir(path) if os.path.isfile(os.path.join(path, d, '__manifest__.py'))]
print('Custom modules:', mods)
"

# Force update a module
docker exec <container_name> odoo -u my_module --stop-after-init

# Install a module from CLI
docker exec <container_name> odoo -i my_module --stop-after-init
```
