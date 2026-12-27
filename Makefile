.PHONY: check fmt generate vsix

VSIX_VERSION = $(shell uv run python -c "from skein_editor.vscode import extension_version; print(extension_version())")

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src
	uv run mypy tests
	uv run pytest -q

fmt:
	uv run ruff format .
	uv run ruff check --fix .

generate:
	uv run skein-editor-generate

# The page in the package is vscode/README.md with words for its pictures: VS Code takes no SVG there.
# Needs Node.js. The first run downloads vsce from the network. Nothing is installed or published.
vsix: generate
	uv run python -c "from pathlib import Path; from skein_editor.vscode import packed_page; \
		Path('vscode/page.md').write_text(packed_page(Path('vscode/README.md').read_text('utf-8')), 'utf-8')"
	cd vscode && npm ci --ignore-scripts --no-audit --no-fund && node build.js
	cd vscode && npx --yes @vscode/vsce@3 package --no-dependencies --allow-missing-repository \
		--readme-path page.md \
		--out skein-$(VSIX_VERSION).vsix
