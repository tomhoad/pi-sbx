ROOT := $(HOME)/.local/share/pi-sbx
BIN := $(HOME)/.local/bin
PYTHON := $(ROOT)/venv/bin/python
POLICIES := $(addprefix config/,network.yaml apis.yaml filesystem.yaml mcp.yaml secrets.yaml providers.yaml certificates.yaml tools.yaml)

.PHONY: test install deps

test: deps
	"$(PYTHON)" -I tests/test_sandbox.py
	bash -n kits/pi/files/home/.pi-sbx/bootstrap.sh
	sbx kit validate ./kits/pi
	sbx kit validate ./kits/new-relic
	node --test tests/nr.test.cjs

deps:
	test -x "$(PYTHON)" || uv venv --no-project --python 3.12 "$(ROOT)/venv"
	uv pip install --python "$(PYTHON)" 'pyyaml==6.0.3'

install: test
	"$(PYTHON)" -I scripts/check_install.py
	install -d -m 700 "$(ROOT)/config" "$(ROOT)/kits"
	mkdir -p "$(BIN)"
	install -m 600 $(POLICIES) "$(ROOT)/config/"
	@set -eu; stage=$$(mktemp -d "$(ROOT)/kits/.build.XXXXXXXX"); \
	trap 'rm -rf "$$stage"' EXIT; \
	for kit in pi new-relic; do \
		sbx kit pack "./kits/$$kit" -o "$$stage/$$kit.zip"; \
	done; \
	mv "$$stage/pi.zip" "$$stage/new-relic.zip" "$(ROOT)/kits/"
	install -m 600 pi-sbx "$(ROOT)/pi-sbx"
	install -m 755 scripts/launcher.sh "$(BIN)/pi-sbx"
	@echo "Installed. Run pi-sbx from your project directory."
	@case ":$$PATH:" in *":$(BIN):"*) ;; *) echo 'Add $(BIN) to your PATH first.' ;; esac
