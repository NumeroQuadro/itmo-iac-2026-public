# Как использованы материалы курса

Основа работы — PDF «Инфраструктура как код ИТМО», выданный 12 ноября. В нём 11 пунктов, допускается любое облако, достаточно одного control plane и одного worker. Для сдачи нужна ссылка на Git с кодом, артефактами и отчётом со скриншотами. [Проверка по пунктам](MAP.md).

## Ansible

| Практика | Приём из занятия | Где посмотреть в проекте |
|---|---|---|
| 1, 2 | Вход по SSH, инвентарь, группы, команда `ping`, настройки проекта | [Пример инвентаря](../ansible/inventory.example.yml), [ansible.cfg](../ansible/ansible.cfg), [генерация и запуск](../scripts/lab.py) |
| 3, 4 | Факты машины, создание каталогов и копирование файлов с заданными правами, синтаксис плейбука и повторный запуск | [Проверки Ubuntu](../ansible/roles/base/tasks/init.yml), [домашние каталоги](../ansible/roles/accounts/tasks/main.yml), [проверка синтаксиса](../scripts/check.py) |
| 5, 6, 7 | Разбивка на роли, общие переменные, значения по умолчанию, `-e @файл` | [site.yml](../ansible/site.yml), [group_vars](../ansible/group_vars/all.yml), [defaults](../ansible/roles/accounts/defaults/main.yml) |
| 8, 9 | `include_tasks`, `assert`, условие `when` | [Начало роли base](../ansible/roles/base/tasks/main.yml), [инициализация кластера](../ansible/roles/control_plane/tasks/main.yml) |
| 10, 11 | Циклы `loop` и `with_nested` | [Пары «пользователь и каталог»](../ansible/roles/accounts/tasks/main.yml) |
| 12, 13 | Теги, список словарей и понятные подписи элементов через `loop_control` | [Этапы плейбука](../ansible/site.yml), [пользователи v2](../versions/v2.json). После полного развёртывания можно отдельно запустить `make deploy V=v2 TAGS=app` |
| 14 | Интерактивный отладчик при намеренной ошибке | При автоматическом запуске используются проверки и сообщения об ошибках. Ожидание ручной команды в отладчике отключено |
| 15 | Шаблоны Jinja2 | [Deployment](../k8s/deployment.yml.j2), [Service](../k8s/service.yml.j2), [RBAC](../k8s/rbac.yml.j2) |
| 16 | Защита секретов, Ansible Vault | Статических учебных паролей в коде нет, хранилище Vault не требуется. [Личные профили](../ansible/roles/access/tasks/main.yml) создаются при запуске, закрыты правами `0600` и `no_log` |
| 17 | Python HTTP-сервис, systemd, проверка через curl. В примере занятия используется порт 8070 | [Сервис Python](../app/server.py) слушает 8080 внутри пода. Его запускает Deployment. Systemd управляет Docker, cri-dockerd и kubelet. Запросы проверяет [verify.py](../scripts/verify.py) |

Прямые ссылки занятия — [установка Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html), [инвентарь](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#intro-inventory), [модуль file](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html). В практиках также есть [установка по дистрибутивам](https://docs.ansible.com/ansible/latest/installation_guide/installation_distros.html) и [выбор интерпретатора](https://docs.ansible.com/ansible-core/2.17/reference_appendices/interpreter_discovery.html).

## От Terraform к двум машинам

- **8 октября.** В занятии с nginx и Redis используются отдельные ресурсы, сеть, привязка образа и порта. В проекте Terraform создаёт сеть и вычислительные ресурсы. Развёртывание контейнеров поручено Kubernetes. [Установка Terraform](https://developer.hashicorp.com/terraform/install#linux) · [Провайдер Docker из примера](https://github.com/kreuzwerker/terraform-provider-docker/releases).
- **15 октября.** В примере Portainer и whoami количество экземпляров вынесено в переменную. Здесь [версия](../versions/v2.json) задаёт CPU, RAM, пользователей и число реплик. Параметры машин обходит `for_each`, а число подов подставляется в `spec.replicas`. Благодаря имени пода видно, кто обслужил запрос.
- **22 октября.** В схеме Excalidraw, PDF и архиве VK Cloud рассмотрены провайдер, ключ SSH, группа безопасности, две ВМ и вывод внутренних адресов. В [Yandex Cloud](../infra/cloud/main.tf) применён тот же порядок. Поля ресурсов, cloud-init и имена параметров относятся к выбранному провайдеру. [Практика VK](https://cloud.vk.ru/docs/tools-for-using-services/terraform/how-to-guides/iaas/create) · [VKCS](https://github.com/vk-cs/terraform-provider-vkcs/releases).

## Kubernetes и Docker

**29 октября.** В файле «Установка кластера K8S» показаны три ВМ, containerd, ветка 1.32, настройка узлов, `kubeadm init` с заданной сетью подов, Flannel и `kubeadm join`. В этой работе оставлены те же этапы, адреса в `/etc/hosts`, отключение swap, драйвер cgroup systemd, проверка через `crictl` и закрепление версий пакетов. В [роли control_plane](../ansible/roles/control_plane/tasks/main.yml) сеть в манифесте Flannel согласована с параметром kubeadm.

По заданию выбран Docker. У kubelet 1.35 нет встроенного интерфейса к Docker Engine, поэтому [роль runtime](../ansible/roles/runtime/tasks/main.yml) устанавливает адаптер cri-dockerd и задаёт сокет CRI. [Установка kubeadm](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/) · [Создание кластера](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/) · [cri-dockerd](https://github.com/Mirantis/cri-dockerd) · [Flannel](https://github.com/flannel-io/flannel/releases/tag/v0.28.11).

Практика «Установка Dashboard» показывает [манифест](https://raw.githubusercontent.com/kubernetes/dashboard/v2.7.0/aio/deploy/recommended.yaml) и [пример доступа](https://github.com/kubernetes-retired/dashboard/blob/master/docs/user/access-control/creating-sample-user.md). Для показа хватает kubectl. Открытого Dashboard и общего токена нет. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) связаны с проверкой прав через `kubectl auth can-i`. Значения секретов для неё читать не требуется.

## Сборка и проверка приложения

**19 ноября и 3 декабря.** В учебных примерах сборка, тесты и передача артефактов разделены на этапы. Этот проект применяет те же приёмы для одного HTTP-сервиса.

В проекте использованы следующие приёмы из этих материалов.

1. Сборка образа с версией, экспорт, проверка архива, передача на вторую машину и сравнение SHA-256. В проекте эту работу выполняет [роль image](../ansible/roles/image/tasks/main.yml) по SSH. Образ загружается в Docker, с которым работает CRI.
2. `imagePullPolicy: Never`, ограничения ресурсов, пробы `/api/health` и порт NodePort 30081. В [роли application](../ansible/roles/application/tasks/main.yml) сначала выполняется `--dry-run=server`, затем `apply` и `rollout status`. После этого проверяются версия и имя пода в ответе.
3. [Материал про rsync](https://cloud.ru/blog/chto-takoye-linux-rsync) и [справочник CI/CD YAML](https://docs.appsec-code.ru/ug/yaml/#specinputsdefault) поясняют доставку и параметры конвейера. В этом проекте передача выполняется модулями `fetch` и `copy`. Удалённый CI не запускался.

Порты, цвета двух версий и разделение прав на чтение и администрирование — решения для демонстрации. Отдельные упражнения по Compose, Dashboard и CI не входят в список 11 пунктов экзамена.
