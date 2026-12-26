#!/bin/bash
# Checks the types and builds the window into the helper.
cd "$(dirname "$0")" && npx tsc --noEmit && npx vite build 2>&1 | grep -iE "error|built in"
