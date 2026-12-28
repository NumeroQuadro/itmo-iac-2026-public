# Инфраструктура как код · ИТМО

Два варианта кластера Kubernetes на Ubuntu 24.04. Terraform создаёт сеть и две ВМ. Ansible устанавливает Docker, cri-dockerd и Kubernetes, настраивает пользователей и запускает приложение. Оно показывает, какой под ответил на HTTP-запрос.

[11 пунктов задания](docs/MAP.md) · [Журналы и снимки](evidence/README.md) · [Запуск в Yandex Cloud](docs/CLOUD.md) · [Показ на Mac](docs/DEFENSE.md)

## Результаты в Yandex Cloud

28 декабря 2026 года обе версии развернули и проверили в Yandex Cloud. Затем Terraform удалил оба стенда. Ниже приведены результаты облачной сборки `74edaad0fecb` для `linux/amd64`.

| Что проверяли | v1 | v2 |
|---|---|---|
| Control plane | 2 vCPU, 2 ГиБ | 2 vCPU, 2 ГиБ |
| Worker | 2 vCPU, 2 ГиБ | 4 vCPU, 4 ГиБ |
| Учётные записи | admin, developer, trainee | admin, developer, auditor |
| Узлы Ready и готовые реплики | [2 узла, 2 реплики](evidence/cloud-v1/verify.txt) | [2 узла, 3 реплики](evidence/cloud-v2/verify.txt) |
| Docker и kubectl без sudo | [6 входов](evidence/cloud-v1/verify.txt#L23-L30) | [6 входов](evidence/cloud-v2/verify.txt#L24-L31) |
| HTTP 200 | [2 NodePort и 2 пода](evidence/cloud-v1/verify.txt#L37-L42) | [2 NodePort и 3 пода](evidence/cloud-v2/verify.txt#L38-L44) |
| Ansible, число успешных задач на cp / worker | [72 / 50](evidence/cloud-v1/deploy.txt#L426-L428) | [74 / 53](evidence/cloud-v2/private-run.txt#L442-L444) |
| После удаления | [6 видов ресурсов, все по нулям](evidence/cloud-v1/cleanup-verified.txt) | [6 видов ресурсов, все по нулям](evidence/cloud-v2/cleanup-verified.txt) |

Оба запуска завершились с `failed=0` и `unreachable=0` на каждой ВМ. В v2 внешний SSH был недоступен. Ansible работал на control plane и подключался к узлам по внутренней сети. [Снимок облачной v2](evidence/cloud-v2/application-replay.png) воспроизводит полученные тогда [HTML](evidence/cloud-v2/application.html) и [JSON](evidence/cloud-v2/application-response.json).

**Облачная v1 · redacted.** Страница открыта через SSH-туннель во время работы стенда. В публичной подборке оставлены только снимки без адресов и данных владельца. Сами изображения не менялись.

![Запрос к работающей облачной v1](evidence/cloud-v1/application.png)

## Какая версия опубликована

Из `app/server.py` удалена строка документации. Она входила в хеш исходников, поэтому ревизия приложения изменилась на `66196f274a7d`. Эту сборку для `linux/arm64` проверили на копиях четырёх локальных ВМ Lima с готовым Kubernetes. [v1](evidence/reviewed/v1/verify.txt) и [v2 после перезапуска](evidence/reviewed/v2/verify.txt) прошли проверку. В Yandex Cloud эту сборку не запускали.

**Публичная копия · redacted.** В журнале каждого стенда реальные адреса и ID заменены метками. В конфигурации для повторения заданы новые частные подсети. Изменённую сетевую конфигурацию проверяли локально с имитацией провайдера. Вся история Git здесь начинается с одного очищенного снимка. Параметры [v1](versions/v1.json) и [v2](versions/v2.json), их манифесты и метаданные образов хранятся раздельно. Старые архивы образов, документы с персональными данными, снимки облачной консоли, ключи и состояние Terraform исключены.

## Проверка без ВМ

После клонирования выполните из корня проекта следующую команду. Нужен только Python 3.10 или новее.

```bash
python3 scripts/check_evidence.py
```

Команда сверяет сохранённые результаты. Она не подключается к Kubernetes. Для проверки самого сервиса запустите `make serve V=v1` или `make serve V=v2`. Откройте [страницу](http://127.0.0.1:18081/) и нажмите «Повторить запрос». При запуске без кластера поля пода и узла пусты. Для остановки нажмите Ctrl+C.

Для проверки Terraform, Ansible, Kubernetes и Python понадобятся Git, Make, Bash, OpenSSH, curl, tar, unzip, shasum и [uv](https://docs.astral.sh/uv/). Используйте короткий путь к проекту, например `~/iac`. Установка зависимостей требует интернета.

```bash
make setup
make check
```

В `make check` входят тесты Python, разбор YAML, проверка инвентаря и плейбука Ansible, схем Kubernetes и RBAC, `terraform fmt`, `validate` и тесты с `mock_provider`. Учётные данные облака для этой команды не нужны.

## Повторение в Lima

На Mac с Apple Silicon нужны 4 ГиБ памяти на пару ВМ v1 и 6 ГиБ на v2, свободное место под диски и интернет для установки пакетов. У версий раздельные диски, ключи и состояния Terraform. После `make setup` и `make check` запустите по очереди оба стенда.

```bash
make local-up V=v1
make deploy V=v1
make verify V=v1
make artifacts V=v1
make tunnel V=v1
```

Проверьте страницу в браузере. Нажмите Enter в окне туннеля и продолжите.

```bash
make local-stop V=v1
make local-up V=v2
make deploy V=v2
make verify V=v2
make artifacts V=v2
make deploy V=v2 TAGS=app
make local-stop V=v2
```

[Роль image](ansible/roles/image/tasks/main.yml) собирает [образ](app/Dockerfile) на control plane, экспортирует его через `docker save` и переносит на worker с проверкой SHA-256. [Проверка артефактов](scripts/artifacts.py) сверяет код в слое, ID образа на двух узлах и манифесты. Архив создаётся в `.run/local-v1/` или `.run/local-v2/`, манифесты и `image.json` — в подкаталоге `export/`. Хеш новой сборки может отличаться от архивного.

Для повторного показа установленного стенда выполните `make demo V=v2`. [Порядок проверки прав и приложения](docs/DEFENSE.md). Членство в группе `docker` даёт широкие права на ВМ. Стенд рассчитан на доверенных пользователей. Все реплики используют один worker, поэтому отказ этого узла остановит приложение.
