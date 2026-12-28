V ?= v1
MODE ?= local
TAGS ?=
NODE ?= worker
# В Make у AS уже есть значение as, поэтому ?= здесь не сработает.
AS = developer
PORT ?= 18081
PY := .venv/bin/python
LAB := $(PY) scripts/lab.py

.PHONY: help setup check serve artifacts local-up local-stop deploy verify login tunnel cloud-prepare cloud-plan cloud-apply cloud-destroy-plan cloud-destroy
help:
	@echo 'Локальная проверка: make setup && make check'
	@echo 'Стенд на Mac: make local-up V=$(V) && make deploy V=$(V) && make verify V=$(V)'
	@echo 'Готовый стенд: make demo V=$(V) | Вход: make login V=$(V) NODE=worker AS=developer'
	@echo 'Артефакты: make artifacts V=$(V) | Остановка: make local-stop V=$(V) | Облако: docs/CLOUD.md'

setup:
	@bash scripts/setup.sh

check:
	@$(PY) scripts/check.py

serve:
	@HOST=127.0.0.1 PORT="$(PORT)" APP_VERSION="$(V)" python3 app/server.py

local-up local-stop:
	@$(LAB) $@ local "$(V)"

cloud-prepare cloud-plan cloud-apply cloud-destroy-plan cloud-destroy:
	@$(LAB) $@ cloud "$(V)"

deploy:
	@$(LAB) deploy "$(MODE)" "$(V)" "$(TAGS)"

verify artifacts:
	@$(LAB) $@ "$(MODE)" "$(V)"

login:
	@$(LAB) login "$(MODE)" "$(V)" "$(NODE)" "$(AS)"

tunnel:
	@$(LAB) tunnel "$(MODE)" "$(V)" "$(PORT)"

.PHONY: demo
demo:
	@$(MAKE) local-up V="$(V)"
	@$(MAKE) verify MODE=local V="$(V)"
	@$(MAKE) tunnel MODE=local V="$(V)" PORT="$(PORT)"
