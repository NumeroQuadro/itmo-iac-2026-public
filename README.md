# Инфраструктура как код

Лабораторная работа ИТМО. В Yandex Cloud последовательно развернули две версии кластера Kubernetes. В каждой версии Terraform создаёт сеть и две ВМ с Ubuntu 24.04. Ansible настраивает Docker, cri-dockerd и Kubernetes, создаёт пользователей и запускает [приложение на Python](app/server.py). На странице видно, какой под ответил на запрос.

[Выполнение 11 пунктов задания](docs/MAP.md) · [Журналы и скриншоты](evidence/README.md) · [Развёртывание в Yandex Cloud](docs/CLOUD.md)

## Что изменилось во второй версии

| Параметр | [v1](versions/v1.json) | [v2](versions/v2.json) |
|---|---|---|
| Control plane | 2 vCPU, 2 ГиБ | 2 vCPU, 2 ГиБ |
| Worker | 2 vCPU, 2 ГиБ | 4 vCPU, 4 ГиБ |
| Пользователи | admin, developer, trainee | admin, developer, auditor |
| Реплики приложения | 2 из 2 готовы | 3 из 3 готовы |

## Результаты в Yandex Cloud

28 декабря 2026 года оба узла каждого кластера перешли в состояние `Ready`. Все три пользователя на каждой ВМ выполнили `docker ps` и команды `kubectl` без `sudo`. Команда `kubectl auth can-i list secrets -n kube-system` вернула `yes` только для `admin`.

| Проверка | v1 | v2 |
|---|---|---|
| Успешные задачи Ansible на cp и worker | [72 и 50](evidence/cloud-v1/deploy.txt#L424-L426) | [74 и 53](evidence/cloud-v2/private-run.txt#L440-L442) |
| Входы на ВМ | [6 из 6](evidence/cloud-v1/verify.txt#L21-L28) | [6 из 6](evidence/cloud-v2/verify.txt#L22-L29) |
| HTTP 200 через NodePort и напрямую к подам | [4 из 4](evidence/cloud-v1/verify.txt#L34-L40) | [5 из 5](evidence/cloud-v2/verify.txt#L35-L42) |

Ansible завершил оба запуска без ошибок. В v2 внешний SSH был недоступен, поэтому Ansible работал на control plane по внутренней сети. После проверки Terraform удалил оба стенда. [Итог v1](evidence/cloud-v1/cleanup-verified.txt) и [итог v2](evidence/cloud-v2/cleanup-verified.txt) подтверждают удаление ВМ, дисков, сетей, подсетей, групп безопасности и адресов.

![Страница v1 через SSH-туннель к кластеру в Yandex Cloud](evidence/cloud-v1/application.png)

В облаке работала сборка `74edaad0fecb` для Linux/amd64. Обновлённую сборку `66196f274a7d` проверили локально на ВМ Lima с Linux/arm64. [Сравнение версий и ответы приложения](evidence/README.md).

## Проверка без виртуальных машин

Для сверки сохранённых результатов нужен Python 3.10 или новее. Из корня проекта выполните `python3 scripts/check_evidence.py`.

Чтобы открыть приложение на [localhost](http://127.0.0.1:18081/), выполните `make serve V=v1` или `make serve V=v2`. Вне Kubernetes поля пода и узла пусты. Для остановки нажмите Ctrl+C.

Для проверки проекта нужны Git, Make, Bash, OpenSSH, curl, tar, unzip, shasum и [uv](https://docs.astral.sh/uv/). Выберите короткий путь к каталогу, например `~/iac`.

```bash
make setup
make check
```

`make check` проверяет код Python, YAML, инвентарь и плейбук Ansible, схемы Kubernetes и RBAC. Тесты Terraform используют `mock_provider`.

## Локальный кластер в Lima

На Mac с Apple Silicon для двух ВМ нужно 4 ГиБ памяти в v1 и 6 ГиБ в v2. После `make setup` выполните команды для первой версии.

```bash
V=v1
make local-up V="$V"
make deploy V="$V"
make verify V="$V"
make artifacts V="$V"
make tunnel V="$V"
```

Откройте [страницу](http://127.0.0.1:18081/) и нажмите «Повторить запрос». Для закрытия туннеля нажмите Enter в терминале. Остановите машины командой `make local-stop V="$V"`. Для второй версии повторите с `V=v2`. [Проверка под разными пользователями](docs/DEFENSE.md).

[Ansible](ansible/roles/image/tasks/main.yml) собирает [Docker-образ](app/Dockerfile) на control plane и переносит его на worker. `make artifacts` сверяет образ на обоих узлах и код в слое Docker. Архив сохраняется в `.run/local-v1/` или `.run/local-v2/`, манифесты и `image.json` находятся в подкаталоге `export/`.

Все реплики работают на одном worker. При его отказе приложение остановится. Группа `docker` даёт широкие права на ВМ, поэтому доступ к ней предназначен для доверенных пользователей.
