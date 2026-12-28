# Показ на подготовленном Mac

Сначала разверните нужную версию по [инструкции](../README.md). В каталоге с созданными ВМ выполните `make demo V=v2`. Команда запускает машины и проверяет уже установленную сборку. Дождитесь `PASS  local / v2` и `HTTP 200`, затем откройте [приложение](http://127.0.0.1:18081/). Оставьте туннель открытым.

## Вход под developer

Во втором терминале из той же папки выполните `make login V=v2 NODE=worker AS=developer`. На worker проверьте ресурсы машины и доступ к кластеру.

```bash
id -un
nproc
free -h
docker ps --format '{{.Names}}' | head -5
kubectl get nodes
kubectl -n demo get deployment,svc,pods -o wide
kubectl auth can-i list secrets -n kube-system
exit 0
```

В v2 у worker четыре ядра и 4 ГиБ памяти. Видны два узла Ready и три реплики. Для developer ожидается `no`. Команда проверяет разрешение, содержимое секретов не запрашивает.

## Вход под admin

На Mac выполните `make login V=v2 NODE=cp AS=admin`. На control plane введите команды.

```bash
id -un
docker version --format '{{.Server.Version}}'
kubectl -n demo rollout status deployment/iac-demo
kubectl auth can-i list secrets -n kube-system
exit 0
```

Для admin ожидается `yes`. На странице несколько раз нажмите «Повторить запрос». Сопоставьте поле «Под» с выводом kubectl. Service может несколько раз подряд выбрать один под. Поэтому `make verify V=v2` дополнительно запрашивает каждый под напрямую.

В первом терминале нажмите Enter, затем выполните `make local-stop V=v2`. Для первой версии замените `V=v2` на `V=v1`. Если ВМ недоступны, используйте [сохранённые материалы](../evidence/README.md).
