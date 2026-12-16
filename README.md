# Спортивный фестиваль школы № 2051

Курсовая работа Севрюкова Александра Геннадьевича (ИКБО-16-25) на тему «Настройка и администрирование системы управления спортивными событиями с автоматической обработкой данных участников».

На сайте можно записаться на соревнование и посмотреть, кто участвует и какие места занял. Организатор вносит результаты. Приложение проверяет введённые значения и распределяет места и медали. Сайт написан на HTML, CSS и JavaScript. Его можно запустить локально через Docker Compose или в Kubernetes на двух узлах.

## Запуск через Docker Compose

Для запуска нужны Docker и Docker Compose. На macOS сначала откройте Docker Desktop. В корне проекта скопируйте `.env.example` в `.env` и задайте `ORGANIZER_PASSWORD`. Храните `.env` у себя на компьютере. Если оставить пароль пустым, сайт и регистрация будут работать, а вход организатора будет закрыт.

```bash
cp -n .env.example .env
# Задайте ORGANIZER_PASSWORD в .env перед запуском.
docker compose up -d --build --wait --wait-timeout 180
```

| Интерфейс | Адрес |
| --- | --- |
| Сайт | [localhost:8080](http://localhost:8080) |
| Каталог через API | [localhost:8080/api/events](http://localhost:8080/api/events) |
| Swagger UI | [localhost:8000/docs](http://localhost:8000/docs) |
| pgAdmin | [localhost:5050](http://localhost:5050) |

Запросы браузера принимает Nginx в сервисе `proxy`. Он отправляет запросы `/api/` в `fastapi` и отдаёт страницы через `frontend`, где другой Nginx обслуживает статические файлы. PostgreSQL работает в сервисе `db`. Сервисы `fastapi` и `pgadmin` используют имя `db` как адрес подключения.

## Регистрация и результаты

1. На странице «Регистрация» укажите ФИО и выберите дисциплину. Если хотите участвовать в нескольких дисциплинах, заполните форму для каждой отдельно.
2. В разделе «Соревнования» откройте нужную дисциплину. Участник появляется в таблице сразу после регистрации. Когда организатор введёт результат, в таблице появится место. За призовое место участник получит медаль.
3. Раскройте раздел «Организатор соревнования» и войдите по паролю. Выберите участника и сохраните его результат. Если исправить или сбросить результат, приложение пересчитает места. Удалить заявку организатор может со страницы участника.

| Дисциплина | Код | Результат | Лучший результат |
| --- | --- | --- | --- |
| Бег на 3 километра | `running` | Секунды | Меньше |
| Подтягивания | `pullups` | Повторения | Больше |
| Отжимания | `pushups` | Повторения | Больше |
| Гибкость | `flexibility` | Сантиметры | Больше |
| Прыжки в длину | `jumps` | Сантиметры | Больше |
| Планка | `plank` | Секунды | Больше |
| Шахматы | `chess` | Итоговые очки из протокола | Больше |

В демонстрационной версии медали зависят от места. При равных результатах участники делят место. Если места распределились как `1, 2, 2, 4`, приложение присудит одно золото и два серебра. Возрастные нормативы можно добавить, когда их утвердит организатор. В шахматах организатор вводит итоговые очки с шагом 0,5.

## База данных и pgAdmin

При запуске с пустым томом `db/init.sql` создаёт схему и добавляет демонстрационные записи. FastAPI применяет `db/001_results.sql`, чтобы добавить две дисциплины и создать таблицу `results`. Заявки хранятся в `participants`. В `events` лежат дисциплины и правила подсчёта, а в `schema_migrations` хранится список выполненных миграций.

Если на Mac остался пустой том от старого запуска, FastAPI сам создаст таблицы после обновления проекта и пересборки. Для базы, где существует только часть таблиц, сначала сделайте резервную копию и проверьте схему через pgAdmin.

Для входа в pgAdmin возьмите `PGADMIN_DEFAULT_EMAIL` и `PGADMIN_DEFAULT_PASSWORD` из `docker-compose.yml`. В меню **Servers → Register → Server** добавьте подключение под любым названием. Укажите адрес `db`, порт `5432`, базу `sports-events`, пользователя `sevrik` и текущий пароль этой роли PostgreSQL.

В Kubernetes адрес и имя базы те же. Пароли задайте при первом развёртывании. Compose использует `POSTGRES_PASSWORD` при создании базы на новом томе. Если роль уже есть, смените её пароль в самом PostgreSQL.

Команда `docker compose down` сохраняет тома. Для переноса базы на другой компьютер сделайте резервную копию и храните её отдельно от Git.

```bash
docker compose exec -T db pg_dump -U sevrik -d sports-events --no-owner --no-acl > /tmp/sports-events.sql
```

## Kubernetes на Linux и macOS

Понадобятся Docker с поддержкой `docker image save --platform`, а также `kind`, `kubectl` и `bash`. Если перед показом запущен Compose, остановите его, чтобы освободить порты `8080` и `5050`.

```bash
kind create cluster --name sports-events --config k8s/kind.yml

docker build -f app/Dockerfile -t sports-events-api:dev .
docker build -t sports-events-web:dev app/nginx
docker pull postgres:17.12-alpine
docker pull nginx:1.30.6
docker pull dpage/pgadmin4:9
bash scripts/load-kind-images.sh sports-events-api:dev sports-events-web:dev \
  postgres:17.12-alpine nginx:1.30.6 dpage/pgadmin4:9
```

Перед первым запуском задайте три пароля в Bash. При вводе символы не отображаются. Пароль организатора понадобится для входа на сайте во время защиты.

```bash
read -rsp 'Пароль PostgreSQL: ' DB_PASSWORD; echo
read -rsp 'Пароль pgAdmin: ' PGADMIN_PASSWORD; echo
read -rsp 'Пароль организатора: ' ORGANIZER_PASSWORD; echo
export DB_PASSWORD PGADMIN_PASSWORD ORGANIZER_PASSWORD
bash scripts/deploy-k8s.sh
bash scripts/check-k8s.sh --full
```

При первом развёртывании скрипт сохраняет пароли в Kubernetes Secret. PostgreSQL работает в StatefulSet и хранит данные в постоянном томе. У pgAdmin есть свой том для настроек. На одном узле работают PostgreSQL, прокси и pgAdmin. На другом работают FastAPI и сервер страниц.

После повторной сборки укажите новые теги образов и передайте оба в `scripts/deploy-k8s.sh`. Kubernetes обновит контейнеры, для которых изменились теги.

```bash
kubectl --context kind-sports-events -n sports-events get pods -o wide
kubectl --context kind-sports-events -n sports-events port-forward svc/proxy 8080:80
```

Пока работает `port-forward`, сайт открывается на [localhost:8080](http://localhost:8080). Для pgAdmin запустите в отдельном терминале `kubectl --context kind-sports-events -n sports-events port-forward svc/pgadmin 5050:80`. Перед удалением кластера kind сделайте копию нужных данных, поскольку постоянные тома удаляются вместе с кластером.

Если при работающем контейнере Kubernetes команда `kubectl` отвечает `EOF`, временно отключите VPN и попробуйте снова. Причиной может быть совпадение подсетей VPN и Docker-сети `kind`. Если сервисы не стартуют, посмотрите их состояние и события через `kubectl --context kind-sports-events -n sports-events get pods,events`.

## CI/CD

[Build and verify](.github/workflows/ci.yml) проверяет проект в Docker Compose при открытии или обновлении pull request и при обновлении `main`. Если проверка `main` прошла, GitHub Actions публикует в GHCR образы API и фронтенда для `linux/amd64` и `linux/arm64`. Тегом служит SHA коммита. Следующая задача скачивает эти образы, запускает их в kind на двух узлах и повторяет тест.

Постоянный стенд обновляет [Deploy to festival stand](.github/workflows/deploy.yml). Настройте в репозитории отдельный runner с меткой `festival-stand` и доступом к кластеру `kind-sports-events`. В окружение `festival-stand` добавьте секреты `DB_PASSWORD`, `PGADMIN_PASSWORD` и `ORGANIZER_PASSWORD`. Затем запустите задачу вручную из `main` и укажите SHA успешной сборки.

## API и проверка

В списке маршрутов префикс `/api` опущен. При обращении через порт `8080` добавьте `/api` перед маршрутом.

| Метод | Маршрут |
| --- | --- |
| `GET` | `/health`, `/events`, `/events/{discipline}` |
| `GET` | `/events/{discipline}/participants`, `/events/{discipline}/results` |
| `GET` | `/participants`, `/participants/{participant_id}` |
| `POST` | `/events/{discipline}/register?name=...` |
| `POST` | `/organizer/login` |
| `GET` | `/organizer/session` |
| `PUT` | `/participants/{participant_id}/result` |
| `DELETE` | `/participants/{participant_id}` |

Для входа отправьте JSON с полем `password`. В ответ API вернёт временный токен. Передайте `Authorization: Bearer <токен>`, чтобы изменить результат или удалить заявку. Запрос `PUT` принимает JSON `{"value": 210}`. Чтобы сбросить результат, передайте `null` в поле результата.

API отвечает `422` при неверном вводе, `401` при запросе без авторизации и `404`, если запись не найдена.

Чтобы проверить запуск через Compose, задайте в терминале тот же `ORGANIZER_PASSWORD` и выполните `python3 scripts/check_festival.py`. Скрипт создаст тестовые заявки, проверит вход организатора и подсчёт мест, а затем удалит эти заявки.

Посмотреть логи можно командой `docker compose logs --tail=100 fastapi db proxy`. Если после пересборки одного контейнера прокси отвечает `502`, перезапустите его командой `docker compose restart proxy`.

Код API находится в `app/main.py`. Скрипт `app/nginx/app.js` определяет текущую страницу по атрибуту `data-page` у `body` и загружает данные через `fetch`. Между страницами можно переходить по обычным HTML-ссылкам. Источник фотографии Steven Lelham с Unsplash указан в [assets/SOURCES.md](app/nginx/assets/SOURCES.md).
