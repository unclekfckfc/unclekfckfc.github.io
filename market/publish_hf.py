#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把价格数据集自动发布到 HuggingFace datasets（有 HF_TOKEN 时）。

没有 token 时只打印计划，不报错——保证流水线在未配置密钥时也不会变红。
"""
import io
import json
import os
import sys
import urllib.request

SRC = 'https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/'
REPO = os.environ.get('HF_DATASET', 'ai-model-prices')
FILES = ['models.csv', 'models.json']


def fetch(name):
    with urllib.request.urlopen(SRC + name, timeout=30) as r:
        return r.read()


def card(rows):
    return f"""---
license: cc-by-4.0
language: [en]
tags: [llm, pricing, api, cost-optimization]
size_categories: [n<1K]
---

# AI Model Prices (daily verified)

{rows} models with per-1M-token input/output price, context window and modality.

Regenerated daily. A price change is only published after the new value holds two
consecutive days, so short-lived provider flapping does not appear as a price cut.

## Files
- `data/models.csv` — id, name, vendor, input_usd_per_mtok, output_usd_per_mtok, context, modality
- `data/models.json` — same records as JSON

## Usage
```python
import pandas as pd
df = pd.read_csv("hf://datasets/{REPO}/data/models.csv")
print(df.sort_values("input_usd_per_mtok").head(10))
```

## License
Data CC BY 4.0. Attribution: the source site URL.
"""


def main():
    blobs = {n: fetch(n) for n in FILES}
    rows = max(0, blobs['models.csv'].count(b'\n') - 1)
    if rows < 400:
        print(f'::error::csv rows too low: {rows}')
        return 1

    token = os.environ.get('HF_TOKEN', '').strip()
    if not token:
        print('DRY RUN — HF_TOKEN 未配置，本次不发布。将执行：')
        print(f'  1. create dataset repo: {REPO} (private=False)')
        for n in FILES:
            print(f'  2. upload data/{n} ({len(blobs[n])} bytes)')
        print(f'  3. upload README.md (dataset card, {rows} rows)')
        print('配置方式：仓库 Settings → Secrets → 新增 HF_TOKEN（huggingface.co/settings/tokens，write 权限）')
        return 0

    try:
        from huggingface_hub import HfApi
    except ImportError:
        print('::error::huggingface_hub 未安装')
        return 1

    api = HfApi(token=token)
    api.create_repo(repo_id=REPO, repo_type='dataset', exist_ok=True, private=False)
    for n in FILES:
        api.upload_file(path_or_fileobj=io.BytesIO(blobs[n]),
                        path_in_repo=f'data/{n}', repo_id=REPO, repo_type='dataset',
                        commit_message=f'data: daily sync {n}')
    api.upload_file(path_or_fileobj=io.BytesIO(card(rows).encode('utf-8')),
                    path_in_repo='README.md', repo_id=REPO, repo_type='dataset',
                    commit_message='docs: dataset card')
    print(json.dumps({'published': REPO, 'rows': rows,
                      'url': f'https://huggingface.co/datasets/{REPO}'}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
