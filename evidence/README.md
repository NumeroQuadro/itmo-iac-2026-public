# Проверка приложения и кластера

## Yandex Cloud, 28 декабря 2026 года

| Версия | Control plane | Worker | Проверка, UTC |
|---|---|---|---|
| v1 | `itmo-v1-cp`, `10.81.0.10` | `itmo-v1-worker`, `10.81.0.11` | [01:03:36](cloud-v1/verify.txt) |
| v2 | `itmo-v2-cp`, `10.82.0.10` | `itmo-v2-worker`, `10.82.0.11` | [01:37:35](cloud-v2/verify.txt) |

| Этап | v1 | v2 |
|---|---|---|
| Terraform | [Создание сети и ВМ](cloud-v1/apply.txt) | [Создание сети](cloud-v2/apply.txt), [итоговая пара ВМ](cloud-v2/private-timer-apply.txt) |
| Ansible | [Установка и запуск](cloud-v1/deploy.txt) | [Запуск с control plane](cloud-v2/private-run.txt) |
| Kubernetes | [Deployment](cloud-v1/deployment.yml), [Service](cloud-v1/service.yml), [RBAC](cloud-v1/rbac.yml) | [Deployment](cloud-v2/deployment.yml), [Service](cloud-v2/service.yml), [RBAC](cloud-v2/rbac.yml) |
| Образ Docker | [Тег, ID и SHA-256](cloud-v1/image.json) | [Тег, ID и SHA-256](cloud-v2/image.json) |
| Узлы, пользователи и HTTP | [2 реплики, 6 входов, 4 ответа](cloud-v1/verify.txt) | [3 реплики, 6 входов, 5 ответов](cloud-v2/verify.txt) |
| Завершение | [Удаление](cloud-v1/destroy.txt), [остатки](cloud-v1/cleanup-verified.txt) | [Удаление](cloud-v2/destroy.txt), [остатки](cloud-v2/cleanup-verified.txt) |

В [выводе Terraform для v1](cloud-v1/apply.txt#L32-L47) пропущены два внешних адреса SSH. В журнале проверки запросы к узлам идут на порт 30081, а к подам на порт 8080.

### v1. Запрос через SSH-туннель

Страница открыта во время работы кластера. Имя пода на снимке есть в [выводе kubectl и ответах HTTP](cloud-v1/verify.txt#L17-L40).

![Приложение v1 в Yandex Cloud](cloud-v1/application.png)

### v2. Запросы из внутренней сети

[Контроллер Ansible](cloud-v2/private-run.txt#L440-L485) получил HTTP 200 от [обоих узлов и каждой из трёх реплик](cloud-v2/verify.txt#L35-L42). На снимке показано локальное воспроизведение сохранённого ответа облачной v2 ([HTML](cloud-v2/application.html), [JSON](cloud-v2/application-response.json)).

![Воспроизведение сохранённого ответа облачной v2](cloud-v2/application-replay.png)

## Локальная проверка в Lima

На четырёх ВМ с установленным Kubernetes собрали и развернули приложение. Для v1 выполнили `make deploy V=v1 TAGS=app`, для v2 — `make deploy V=v2 TAGS=app`. При повторном применении Ansible на всех узлах показал `changed=0`.

| Этап | v1 | v2 |
|---|---|---|
| Сборка | [Ansible](reviewed/v1/build.txt), [образ](reviewed/v1/image.json) | [Ansible](reviewed/v2/build.txt), [образ](reviewed/v2/image.json) |
| Повторное применение | [v1](reviewed/v1/repeat.txt) | [v2](reviewed/v2/repeat.txt) |
| Проверка кластера | [2 реплики](reviewed/v1/verify.txt) | [3 реплики после перезапуска](reviewed/v2/verify.txt) |
| SSH-туннель | [Ответ v1](reviewed/v1/tunnel.txt) | [Ответ v2](reviewed/v2/tunnel.txt) |

После перезапуска локальной v2 браузер получил [пять ответов от трёх подов](reviewed/v2/browser-responses.json). На странице последние запросы показаны сверху.

![Локальная v2 после перезапуска](reviewed/v2/application.png)

[К описанию работы](../README.md) · [Выполнение задания](../docs/MAP.md)
