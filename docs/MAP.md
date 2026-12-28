# Выполнение задания

| № | Задание | Реализация и результат |
|---|---|---|
| 1 | Описать облачные ВМ в Terraform | [Сеть и две ВМ](../infra/cloud/main.tf), [группа безопасности](../infra/cloud/secgroup.tf), [параметры узлов](../infra/cloud/outputs.tf). [Terraform создал пять ресурсов](../evidence/cloud-v1/apply.txt#L11-L28). |
| 2 | Обновить пакеты, установить Docker и настроить доступ без sudo | Роли [base](../ansible/roles/base/tasks/main.yml), [runtime](../ansible/roles/runtime/tasks/main.yml), [accounts](../ansible/roles/accounts/tasks/main.yml) и [access](../ansible/roles/access/tasks/main.yml). Docker подключён к kubelet через cri-dockerd. [Входы admin и developer на оба узла](../evidence/cloud-v1/verify.txt#L21-L28). |
| 3 | Установить Kubernetes | [Инициализация control plane и Flannel](../ansible/roles/control_plane/tasks/main.yml), [подключение worker](../ansible/roles/worker/tasks/main.yml). [Оба узла Ready](../evidence/cloud-v1/verify.txt#L3-L8). |
| 4 | Написать приложение | [HTTP-сервер](../app/server.py) возвращает версию и имя пода. [Страница](../app/index.html), [тесты](../tests/test_app.py), [скриншот v1](../evidence/cloud-v1/application.png). |
| 5 | Собрать Docker-образ | [Dockerfile](../app/Dockerfile), [сборка и передача на worker](../ansible/roles/image/tasks/main.yml), [проверка слоёв](../scripts/artifacts.py). Тег и хеши из [image.json](../evidence/cloud-v1/image.json) совпадают с [журналом v1](../evidence/cloud-v1/verify.txt#L30-L32). |
| 6 | Описать Deployment | [Deployment](../k8s/deployment.yml.j2) задаёт реплики, образ и проверки готовности. [Service](../k8s/service.yml.j2) открывает NodePort. [Ansible](../ansible/roles/application/tasks/main.yml) проверяет манифесты, [применяет их и ждёт запуска подов](../evidence/cloud-v2/private-run.txt#L406-L422). |
| 7 | Сохранить код и артефакты v1 в Git | [Параметры v1](../versions/v1.json), [готовые манифесты и журналы](../evidence/cloud-v1/), [проверка образа](../evidence/cloud-v1/artifacts.txt). Для экспорта после локального развёртывания служит `make artifacts V=v1`. |
| 8 | Изменить CPU, RAM и пользователей | В [v2](../versions/v2.json) у worker 4 vCPU и 4 ГиБ вместо 2 vCPU и 2 ГиБ. Пользователя trainee заменил auditor. [Тест различий](../tests/test_releases.py). |
| 9 | Подготовить код второй инфраструктуры | [Terraform](../infra/cloud/main.tf), [плейбук Ansible](../ansible/site.yml) и [шаблоны Kubernetes](../k8s/) используют [профиль v2](../versions/v2.json). [Тест Terraform](../infra/cloud/tests/v2.tftest.hcl). |
| 10 | Развернуть v2 с приложением | [Создание ВМ](../evidence/cloud-v2/private-timer-apply.txt), [итог Ansible](../evidence/cloud-v2/private-run.txt#L440-L442), [три реплики, шесть входов и пять HTTP 200](../evidence/cloud-v2/verify.txt), [ответ API](../evidence/cloud-v2/application-response.json). |
| 11 | Сохранить код и артефакты v2 с версионированием | [Файлы v2](../evidence/cloud-v2/), [Deployment](../evidence/cloud-v2/deployment.yml), [метаданные образа](../evidence/cloud-v2/image.json). Тег образа содержит версию и хеш исходников приложения. |

Различия профилей показывает команда `git diff HEAD:versions/v1.json HEAD:versions/v2.json`.

[Результаты и скриншоты](../evidence/README.md) · [Повторение в облаке](CLOUD.md) · [Материалы курса](SOURCES.md)
