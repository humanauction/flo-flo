find . \
  \( \
    -path "*/node_modules" -o \
    -path "*/.git" -o \
    -path "*/.github" -o \
    -path "*/.venv" -o \
    -path "*/.next" -o \
    -path "*/dist" -o \
    -path "*/.pytest_cache" -o \
    -path "*/.ruff_cache" -o \
    -path "*/__pycache__" -o \
    -path "*/.vscode" -o \
    -path "*/.idea" \
  \) -prune -o \
  -print \
| sed 's|^\./||' \
> project-tree.txt