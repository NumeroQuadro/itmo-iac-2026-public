# Все 11 пунктов задания

[Результаты и снимки](../evidence/README.md) · [Повторение в облаке](CLOUD.md) · [Связь с практическими занятиями](SOURCES.md)

Логи v1 и v2 относятся к двум реальным развёртываниям в Yandex Cloud. В публичной конфигурации заменены сетевые диапазоны. Эти диапазоны не следует принимать за адреса из журналов.

| № | Что требовалось | Реализация и проверка |
|---|---|---|
| 1 | Описать ВМ в облаке через Terraform | [ВМ и сеть](../infra/cloud/main.tf), [правила доступа](../infra/cloud/secgroup.tf), [выходы](../infra/cloud/outputs.tf). [Создание пяти ресурсов v1](../evidence/cloud-v1/apply.txt#L13-L30). |
| 2 | Обновить пакеты, настроить Docker как CRI и доступ developer и admin без sudo | Роли [base](../ansible/roles/base/tasks/main.yml), [runtime](../ansible/roles/runtime/tasks/main.yml), [accounts](../ansible/roles/accounts/tasks/main.yml) и [access](../ansible/roles/access/tasks/main.yml). На каждой ВМ проверены Docker, kubectl и [права всех трёх пользователей](../evidence/cloud-v2/verify.txt#L24-L31). |
| 3 | Установить Kubernetes минимум на 1 control plane и 1 worker | [kubeadm init и Flannel](../ansible/roles/control_plane/tasks/main.yml), [join](../ansible/roles/worker/tasks/main.yml). Оба узла [Ready](../evidence/cloud-v1/verify.txt#L5-L10). |
| 4 | Написать приложение | [Python](../app/server.py), [страница](../app/index.html), [тесты](../tests/test_app.py). `make serve V=v1` запускает веб-сервис без кластера. [Снимок v1](../evidence/cloud-v1/application.png). |
| 5 | Создать Docker-образ | [Dockerfile](../app/Dockerfile), [сборка и передача](../ansible/roles/image/tasks/main.yml), [проверка слоёв](../scripts/artifacts.py). Сверьте [image.json](../evidence/cloud-v1/image.json) с [выводом проверки](../evidence/cloud-v1/verify.txt#L32-L34). |
| 6 | Написать Deployment | [Шаблон](../k8s/deployment.yml.j2), [Service](../k8s/service.yml.j2), [применение манифестов](../ansible/roles/application/tasks/main.yml). [Проверка на API Kubernetes и ожидание реплик](../evidence/cloud-v2/private-run.txt#L408-L425). |
| 7 | Сохранить код и артефакты в Git | [Параметры v1](../versions/v1.json), [Deployment v1](../evidence/cloud-v1/deployment.yml), [манифесты, журналы и описание образа](../evidence/cloud-v1/). Локальный экспорт воспроизводится через `make artifacts V=v1` после развёртывания. |
| 8 | Изменить CPU, RAM и пользователей | [v1](../versions/v1.json) и [v2](../versions/v2.json). Worker вырос с 2 до 4 vCPU и с 2 до 4 ГиБ. Вместо trainee добавлен auditor. [Тест различий](../tests/test_releases.py). |
| 9 | Подготовить код новой инфраструктуры | [Параметры v2](../versions/v2.json) поступают в [Terraform](../infra/cloud/main.tf), [плейбук](../ansible/site.yml) и [шаблоны Kubernetes](../k8s/). [Тест Terraform v2](../infra/cloud/tests/v2.tftest.hcl). |
| 10 | Поднять новую инфраструктуру с приложением | [Итоговая замена ВМ](../evidence/cloud-v2/private-timer-apply.txt), [Ansible на control plane](../evidence/cloud-v2/private-run.txt#L442-L444), [три реплики и пять HTTP 200](../evidence/cloud-v2/verify.txt), [ответ API](../evidence/cloud-v2/application-response.json). |
| 11 | Сохранить новую версию и артефакты с версионированием | [Deployment v2](../evidence/cloud-v2/deployment.yml), [образ v2](../evidence/cloud-v2/image.json), [результаты v2](../evidence/cloud-v2/), [последующая локальная сборка](../evidence/reviewed/v2/). Версия и ревизия приложения входят в тег образа. |

## Как сопоставить версии

Команда `git diff HEAD:versions/v1.json HEAD:versions/v2.json` показывает изменения профиля. `git ls-tree -r HEAD evidence/cloud-v1 evidence/cloud-v2` перечисляет зафиксированные артефакты. Изначальные коммиты и теги остались в закрытом архиве. Публичная история подтверждает состав экспортированного снимка и не позволяет восстановить хронологию прежних коммитов.
