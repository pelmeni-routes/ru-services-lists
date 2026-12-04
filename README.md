# ru-services-lists

Сети и домены крупных российских онлайн-сервисов: банки и платёжные системы, госсервисы, маркетплейсы и ритейл, VK, Яндекс, операторы связи, приложения. Отдельный список — сервисы определения IP-адреса и трекеры. Сети берутся по номерам AS из открытых данных маршрутизации RIPE NCC. Набор обновляется каждый день, подписывается и выкладывается в форматах для серверов, роутеров и клиентов с маршрутизацией по правилам.

Набор открыт для администраторов сетей, серверов и роутеров, авторов клиентов и всех, кому нужны такие списки. Условия — лицензия [MIT](LICENSE).

[English below](#english)

## Зачем

Набор нужен там, где трафик к российским онлайн-сервисам обрабатывают отдельно от остального:

- маршрутизация по назначению (policy-based routing): трафик к сервисам набора идёт напрямую через основной канал провайдера, а не через другой шлюз;
- правила межсетевого экрана и политики доступа на серверах;
- аналитика и учёт трафика по назначению.

## Как применять

Ниже два варианта. Можно взять один из них или оба.

### Маршрутизация по назначению

Адреса и домены набора идут напрямую через основной канал провайдера, остальной трафик — по вашим правилам, например через другой шлюз. Примеры ниже: sing-box, mihomo, Xray, Happ, MikroTik.

### Запрет исходящих соединений на сервере (необязательно)

Правило межсетевого экрана на сервере отклоняет исходящие соединения к адресам и доменам набора. Примеры ниже: nftables, sing-box и Xray на сервере.

Что учесть перед включением:

- трафик, который проходит через такой сервер, к сервисам набора (банки, госсервисы, маркетплейсы, почта, соцсети) не дойдёт: приложение покажет ошибку сети, сайт не загрузится;
- ложные срабатывания (см. «Ограничения») тоже попадают под запрет, и сразу для всех, чей трафик идёт через сервер;
- запрет обычно включают вместе с маршрутизацией по назначению на клиентах: трафик к сервисам набора идёт напрямую, а запрет срабатывает только для клиентов, которые правила не применили.

## Что внутри

Источник — каталог `data/` в ветке `main`.

- **Сети по AS (RIPE).** Автономные системы и отдельные сети компаний: VK, Яндекс, банки и платёжные системы, госсервисы, ритейл и маркетплейсы, приложения (видеосервисы, карты, работа, антивирус), личные кабинеты операторов связи. Префиксы каждой AS берутся из RIPEstat при ежедневной сборке.
- **Российские службы защиты от DDoS**, через которые работают сервисы набора (Servicepipe, Qrator, StormWall, NGENIX и другие), входят сетями — с ложными срабатываниями, см. «Ограничения».
- **Облака вычитаются.** Публичные облака (Яндекс Облако, Selectel, Cloud.ru, MTS Cloud) в набор не входят. Сети облаков, колокации и аренды серверов внутри AS компаний (например, VK Cloud в AS47764) вычитаются из набора: там работают сторонние клиенты.
- **Общие CDN и хостинги — только доменами.** Если сервис отдаётся через CDN или хостинг с сотнями сторонних клиентов, в набор попадают домены сервиса, а не сети CDN.
- **Домены** сервисов по категориям, включая домены операторов связи.
- **Сервисы определения IP-адреса, трекеры и MAX.** Российские сервисы определения адреса (`ip.mail.ru`, `ipv4-internet.yandex.net`, `2ip.ru` и другие), счётчики и SDK аналитики, мессенджер MAX. Применяются так же, как остальной набор: в клиенте напрямую, на сервере — запрет, если он включён.
- **Зарубежные сервисы определения IP-адреса** — отдельный файл, подключается по выбору и только в клиенте (почему — в «Ограничениях»).

Каждая строка данных содержит доказательство и дату проверки. Как предложить сервис — [CONTRIBUTING.md](CONTRIBUTING.md).

## Файлы

Готовые файлы лежат в ветке `release` (один коммит, перезаписывается при каждом изменении набора). Текстовые списки и история изменений — в ветке `main`: `lists/*.txt` и [CHANGELOG.md](CHANGELOG.md).

| Файл | Содержимое | Где использовать |
|---|---|---|
| `ipv4.txt`, `ipv6.txt` | сети набора, по CIDR в строке | свои скрипты, маршрутизация |
| `domains.txt` | домены сервисов в формате v2fly, по правилу в строке | DNS-маршрутизация, свои скрипты |
| `checkers.txt` | российские сервисы определения IP-адреса, трекеры и MAX, формат v2fly | клиент и сервер |
| `checkers-direct-only.txt` | зарубежные сервисы определения IP-адреса, формат v2fly | только клиент, по выбору |
| `ru-services.json` | всё вместе, плоскими списками | свои сборки |
| `ru-services.nft` | nftables: таблица `inet ru_services`, наборы `ru4` и `ru6` | сервер на Linux |
| `ru-services.ipset` | `ipset restore`: наборы `ru-services-v4`, `ru-services-v6` | сервер с iptables |
| `ru-services.rsc` | MikroTik: скрипт RouterOS, address-list `ru-services` | роутер |
| `happ-direct.json` | `DirectSites` и `DirectIp` для профиля маршрутизации | Happ |
| `geoip.dat`, `geosite.dat` | Xray/V2Ray: `geoip:ru-services`, `geosite:ru-services`, `geosite:ru-checkers` | Xray: клиент и сервер |
| `ru-services-ip.srs`, `ru-services-domains.srs`, `ru-checkers.srs` | sing-box rule-set | sing-box, Hiddify |
| `ru-services-ip.mrs`, `ru-services-domains.mrs`, `ru-checkers.mrs`, те же имена `.yaml` | mihomo rule-provider | mihomo, Clash Verge, FlClash |
| `manifest.json` | время снимка RIPE, число записей, sha256 и размер каждого файла | проверка загрузки |
| `manifest.json.sig` | подпись `manifest.json` | проверка подлинности |

`domains.txt`, `checkers.txt` и `checkers-direct-only.txt` записаны в синтаксисе v2fly/domain-list-community: `domain:example.ru` — домен и все его поддомены, `full:host.example.ru` — только этот хост. Голые имена без префиксов (разница между доменом и хостом при этом теряется):

```
cut -d: -f2- domains.txt
```

`ru-services.json` — один объект без разбивки по сервисам и категориям: `fetched` (время последнего изменения сетей в снимке RIPEstat, а не последней проверки), `ipv4`, `ipv6` (списки CIDR), `domains`, `checkers`, `checkers-direct-only` (списки правил v2fly, как в txt-файлах).

## Адреса загрузки

```
https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/<файл>
https://cdn.jsdelivr.net/gh/pelmeni-routes/ru-services-lists@release/<файл>
```

## Как обновляется

Сборка идёт каждый день в 02:20 UTC (05:20 МСК), а также при каждом изменении `data/` в `main`. Ветка `release` перезаписывается только если набор изменился. В ветке `status` один файл `last-build.txt`: время последней успешной сборки и коммит `main`, из которого она собрана; он обновляется при каждой сборке, даже если набор не изменился. raw.githubusercontent.com кэширует файлы до 5 минут, jsDelivr — до 12 часов. Обновлять файлы у себя достаточно раз в сутки.

`fetched` в `manifest.json` — время последнего изменения сетей, а не последней проверки: если префиксы не изменились, оно остаётся прежним. Признака «проверено сегодня» в выпуске нет; когда набор менялся в последний раз, видно по [CHANGELOG.md](CHANGELOG.md) и по дате коммита ветки `release`.

Защита от сломанного выпуска:

- выпуск без подписи не публикуется;
- если RIPEstat не ответил по какой-то AS, она до 7 дней держится на префиксах из прошлого снимка; с 8-го дня обновление останавливается целиком, и выпуск остаётся прежним, пока мейнтейнер не разберётся;
- если набор вырос или уменьшился больше чем на 20 %, публикация ждёт ручной проверки.

## Проверка подлинности

Каждый выпуск подписан SSH-ключом: `manifest.json.sig` — подпись `manifest.json` (`ssh-keygen -Y sign -n ru-services-lists`), а в `manifest.json` записан sha256 каждого файла. Публичный ключ лежит в файле `allowed_signers` в корне ветки `main`:

```
ru-services-lists ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMOX6jpBJs4COLEjj3A+hGZg8KstVqjizjOSZvTc2tp6
```

Сохраните ключ у себя один раз и сверьте его с `allowed_signers` в `main`. Ключ, скачанный вместе с файлами, ничего не доказывает.

```
install -d /etc/ru-services-lists
echo 'ru-services-lists ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMOX6jpBJs4COLEjj3A+hGZg8KstVqjizjOSZvTc2tp6' \
  > /etc/ru-services-lists/allowed_signers
```

Проверка вручную (Linux, OpenSSH 8.1+, jq): сначала подпись манифеста, потом sha256 файла по манифесту. Файлы скачиваются в новый временный каталог.

```
dir=$(mktemp -d) && cd "$dir"
base=https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release
curl -fsSL --remote-name-all "$base/manifest.json" "$base/manifest.json.sig" "$base/ipv4.txt"
ssh-keygen -Y verify -f /etc/ru-services-lists/allowed_signers -I ru-services-lists \
  -n ru-services-lists -s manifest.json.sig < manifest.json
echo "$(jq -r '.files["ipv4.txt"].sha256' manifest.json)  ipv4.txt" | sha256sum -c -
```

Для cron — скрипт `/usr/local/bin/ru-services-fetch`, им пользуются примеры ниже. Он скачивает манифест, подпись и указанные файлы в пустой каталог и завершается с ошибкой, если не сошлась подпись или хоть одна сумма:

```sh
#!/bin/sh
# usage: ru-services-fetch DIR FILE...
set -eu
base=https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release
cd "$1"
shift
for f in manifest.json manifest.json.sig "$@"; do
  curl -fsSL -o "$f" "$base/$f"
done
ssh-keygen -Y verify -f /etc/ru-services-lists/allowed_signers -I ru-services-lists \
  -n ru-services-lists -s manifest.json.sig < manifest.json > /dev/null
for f in "$@"; do
  echo "$(jq -r --arg f "$f" '.files[$f].sha256' manifest.json)  $f" | sha256sum -c --quiet -
done
```

Клиенты sing-box, mihomo и Xray скачивают файлы сами и подпись не проверяют. Если проверка нужна и там, раздавайте клиентам файлы со своего сервера после проверки.

## Примеры подключения

Примеры с пометкой «сервер» относятся ко второму варианту, запрету исходящих соединений на сервере. Он необязателен; последствия — в разделе «Как применять».

### nftables (сервер)

`ru-services.nft` создаёт таблицу `inet ru_services` с наборами `ru4`, `ru6` и при повторной загрузке заменяет их содержимое. Наборы видны только правилам своей таблицы, поэтому цепочки добавляются в неё же:

```
include "/etc/nftables.d/ru-services.nft"

table inet ru_services {
	chain output {
		type filter hook output priority filter; policy accept;
		ip daddr @ru4 reject
		ip6 daddr @ru6 reject
	}
	chain forward {
		type filter hook forward priority filter; policy accept;
		ip daddr @ru4 reject
		ip6 daddr @ru6 reject
	}
}
```

`output` — для соединений, которые открывает сам сервер (например, Xray или sing-box на нём), `forward` — для трафика, который сервер пересылает как шлюз.

Ежедневное обновление — скрипт `/usr/local/sbin/ru-services-nft-update`. Он скачивает файл через `ru-services-fetch` (подпись и sha256), затем проверяет, что в файле только объявление таблицы и наборов, `flush set`, `add element`, сети и скобки. Любая другая строка — отказ, `nft -f` не запускается:

```sh
#!/bin/sh
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
ru-services-fetch "$dir" ru-services.nft
f=$dir/ru-services.nft
if grep -vEq '^(#!/usr/sbin/nft -f|table inet ru_services \{|[[:blank:]]*set ru[46] \{ type ipv[46]_addr; flags interval; \}|flush set inet ru_services ru[46]|add element inet ru_services ru[46] \{|[[:blank:]]*[0-9a-f.:]+/[0-9]{1,3},?|\})$' "$f"; then
  echo "ru-services.nft: unexpected lines, not applied" >&2
  exit 1
fi
nft -c -f "$f"
install -m 644 "$f" /etc/nftables.d/ru-services.nft
nft -f /etc/nftables.d/ru-services.nft
```

В crontab:

```
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
20 4 * * * ru-services-nft-update
```

nftables работает только с адресами. Домены и сервисы определения IP-адреса на сервере закрываются правилами sing-box или Xray (примеры ниже).

### sing-box

Клиент:

```json
{
  "route": {
    "rule_set": [
      { "type": "remote", "tag": "ru-services-ip", "format": "binary",
        "url": "https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-services-ip.srs",
        "update_interval": "1d" },
      { "type": "remote", "tag": "ru-services-domains", "format": "binary",
        "url": "https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-services-domains.srs",
        "update_interval": "1d" },
      { "type": "remote", "tag": "ru-checkers", "format": "binary",
        "url": "https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-checkers.srs",
        "update_interval": "1d" }
    ],
    "rules": [
      { "action": "sniff" },
      { "rule_set": ["ru-services-ip", "ru-services-domains", "ru-checkers"], "outbound": "direct" }
    ]
  }
}
```

Сервер: те же `rule_set`, правило `{ "rule_set": [...], "action": "reject" }`. IP-наборы собраны в формате версии 1 (sing-box 1.8+), доменные — версии 2 (sing-box 1.10+).

### mihomo

```yaml
rule-providers:
  ru-services-ip:
    type: http
    behavior: ipcidr
    format: mrs
    url: https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-services-ip.mrs
    path: ./rules/ru-services-ip.mrs
    interval: 86400
  ru-services-domains:
    type: http
    behavior: domain
    format: mrs
    url: https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-services-domains.mrs
    path: ./rules/ru-services-domains.mrs
    interval: 86400
  ru-checkers:
    type: http
    behavior: domain
    format: mrs
    url: https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ru-checkers.mrs
    path: ./rules/ru-checkers.mrs
    interval: 86400
rules:
  - RULE-SET,ru-services-domains,DIRECT
  - RULE-SET,ru-checkers,DIRECT
  - RULE-SET,ru-services-ip,DIRECT
  # ... остальные правила
```

Правила набора ставятся выше остальных правил маршрутизации. Для клиентов без поддержки mrs — `format: yaml` и файлы `.yaml`.

### Xray

Чтобы не заменять стандартные `geoip.dat` и `geosite.dat`, сохраните файлы под другими именами в каталог ресурсов Xray (обычно `/usr/local/share/xray`). Файлы копируются, только если `ru-services-fetch` проверил подпись и суммы:

```
dir=$(mktemp -d) &&
  ru-services-fetch "$dir" geoip.dat geosite.dat &&
  install -m 644 "$dir/geoip.dat" /usr/local/share/xray/ru-geoip.dat &&
  install -m 644 "$dir/geosite.dat" /usr/local/share/xray/ru-geosite.dat
rm -rf "$dir"
```

Сервер (`block` — outbound `blackhole`):

```json
{
  "routing": {
    "rules": [
      { "type": "field", "outboundTag": "block",
        "domain": ["ext:ru-geosite.dat:ru-services", "ext:ru-geosite.dat:ru-checkers"] },
      { "type": "field", "outboundTag": "block",
        "ip": ["ext:ru-geoip.dat:ru-services"] }
    ]
  }
}
```

В клиенте те же правила с `"outboundTag": "direct"` (outbound `freedom`).

### Happ

`happ-direct.json` — фрагмент профиля маршрутизации с полями `DirectSites` и `DirectIp`. Добавьте его списки к своему профилю, например через jq:

```
dir=$(mktemp -d) && ru-services-fetch "$dir" happ-direct.json &&
jq -s '.[0] + {DirectSites: (.[0].DirectSites + .[1].DirectSites), DirectIp: (.[0].DirectIp + .[1].DirectIp)}' \
  my-profile.json "$dir/happ-direct.json" > profile.json &&
printf 'happ://routing/add/%s\n' "$(base64 < profile.json | tr -d '\n')"
rm -rf "$dir"
```

Фрагмент не трогает `Geoipurl` и `Geositeurl` вашего профиля: Happ принимает по одному гео-файлу на профиль и обновляет их не чаще раза в неделю, поэтому набор передаётся списками.

### MikroTik (RouterOS 7)

Загрузка и ежедневное обновление списка. Скрипт скачивает `ipv4.txt` и добавляет в address-list только строки вида `адрес/длина`; остальное пропускает. Если загрузка не удалась, старый список не трогается:

```
/system script add name=ru-services-update source={
  :local url "https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/ipv4.txt"
  :local data ([/tool fetch url=$url check-certificate=yes output=user as-value]->"data")
  :if ([:len $data] = 0) do={ :error "ru-services: empty download" }
  /ip firewall address-list remove [find list=ru-services]
  :local pos 0
  :while ($pos < [:len $data]) do={
    :local end [:find $data "\n" $pos]
    :if ([:typeof $end] = "nil") do={ :set end [:len $data] }
    :local line [:pick $data $pos $end]
    :if ($line ~ "^[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+/[0-9]+\$") do={
      /ip firewall address-list add list=ru-services address=$line
    }
    :set pos ($end + 1)
  }
}
/system scheduler add name=ru-services-update interval=1d on-event=ru-services-update
```

`output=user` принимает до 64 КБ, `ipv4.txt` сейчас около 6 КБ. `check-certificate=yes` требует корневых сертификатов в хранилище роутера (`/certificate`). RouterOS не умеет проверять SSH-подпись. Если она нужна, проверяйте файл на своём Linux-сервере (`ru-services-fetch`) и отдавайте роутеру оттуда.

Есть и готовый `ru-services.rsc` для `/import` (IPv4 и IPv6). `/import` выполняет скачанный файл как скрипт RouterOS со всеми правами. Используйте его, только если доверяете источнику и проверили подпись файла.

Если трафик локальной сети по умолчанию идёт через второй шлюз (таблица маршрутизации `alt-gw`), адреса из списка в неё не помечаются и уходят через основной канал:

```
/ip firewall mangle add chain=prerouting src-address=192.168.88.0/24 dst-address-list=!ru-services \
  action=mark-routing new-routing-mark=alt-gw passthrough=no
```

Пока скрипт загружает новый список, на несколько секунд список пуст и трафик к сервисам идёт через второй шлюз.

## Ограничения

- **Ложные срабатывания.** В набор входят сети российских служб защиты от DDoS и CDN, через которые работают банки и госсервисы. За ними есть и другие сайты: правила маршрутизации отправят их напрямую, а запрет на сервере закроет и их. Сообщить о таком сайте — issue «Ложное срабатывание».
- **Набор неполный.** Сервисы на общих CDN входят в него только доменами, и соединение по адресу без домена правило не поймает. Новые сети компаний, сторонние SDK и сервисы определения IP-адреса попадают в набор только после проверки и следующей сборки.
- **Зарубежные сервисы определения IP-адреса** (ipify, ifconfig.me, checkip.amazonaws.com) лежат отдельно в `checkers-direct-only.txt` и в общий набор не входят. Зарубежные сервисы геолокации (ipapi.is, iplocate.io и другие) описаны в `data/checkers.tsv`, но в выпуск не попадают. Российские приложения к ним обращаются, но это сервисы общего назначения, ими пользуются приложения по всему миру. Если направить их напрямую, все приложения на устройстве получат от них адрес основного канала, а Cloudflare, AWS и другие владельцы этих сервисов будут его видеть. Решает администратор, поэтому файл подключается вручную и только в клиенте. Без него приложение может увидеть, что российские и зарубежные сервисы возвращают разные адреса. На сервере эти сервисы не запрещаются.

## Как предложить изменение

Ошибки, ложные срабатывания и новые сервисы — через issues, правки данных — через pull request в репозитории https://github.com/pelmeni-routes/ru-services-lists. Правила и формат данных — [CONTRIBUTING.md](CONTRIBUTING.md).

## Правила использования

1. Пользоваться можно бесплатно и для любых целей, включая коммерческие, по лицензии MIT. Если раздаёте копию набора или собираете на нём свой, сохраните файлы `LICENSE` и `NOTICE`. Ссылка на этот репозиторий приветствуется.
2. Гарантий нет. Набор может ошибаться и в обе стороны: пропускать сети сервисов и захватывать чужие. Проверяйте результат у себя до того, как включать правило для пользователей. За применение отвечает тот, кто применяет.
3. Перед применением на серверах и роутерах проверяйте подпись `manifest.json.sig` и суммы файлов (раздел «Проверка подлинности»).
4. Забирайте файлы не чаще раза в час, достаточно раза в сутки. Если раздаёте набор многим устройствам, держите копию у себя или берите файлы через jsDelivr, а не направляйте все устройства на raw.githubusercontent.com.
5. Имена файлов, наборов (`ru4`, `ru6`, `ru-services`) и тегов (`ru-services`, `ru-checkers`) стабильные. Если что-то из них изменится, это будет записано в CHANGELOG заранее, и старое имя продержится не меньше 30 дней.
6. Набор — список адресов, а не разрешение на что-либо. Не используйте его для сканирования, нагрузки или атак на перечисленные сервисы.
7. Ошибки и предложения — через issues. Не присылайте в issue личные данные, адреса своих пользователей и ключи доступа.
8. Данные о маршрутизации получены из RIPE NCC и подчиняются их условиям; источники перечислены в [NOTICE](NOTICE).

## Лицензия и источники

[MIT](LICENSE). Источники данных и их условия — [NOTICE](NOTICE).

---

## English

Networks and domains of major Russian online services: banks and payment systems, government services, marketplaces and retail, VK, Yandex, telecom operators, apps. A separate list covers IP address lookup services and trackers. Networks are taken by AS number from RIPE NCC open routing data. The set is updated every day, signed and published in formats for servers, routers and clients with rule-based routing.

Network, server and router administrators, client authors and anyone else who needs such lists are free to use it under the [MIT](LICENSE) license.

### Why

The set is for places where traffic to Russian online services is handled apart from the rest:

- policy-based routing: traffic to the listed services goes direct over the provider's main link instead of another gateway;
- firewall rules and access policies on servers;
- traffic analytics and accounting by destination.

### How to apply

There are two options; use one of them or both.

**Policy-based routing.** Addresses and domains of the set go direct over the provider's main link, the rest of the traffic follows your own rules, for example through another gateway. Examples above: sing-box, mihomo, Xray, Happ, MikroTik.

**Denying outbound connections on a server (optional).** A firewall rule on the server rejects outbound connections to the addresses and domains of the set. Examples above: nftables, and sing-box and Xray on the server.

Before turning it on, consider:

- traffic that passes through such a server will not reach the listed services (banks, government services, marketplaces, mail, social networks): apps show a network error, sites do not load;
- false positives are denied too, for everyone whose traffic goes through the server;
- the rule is usually paired with policy-based routing on clients: traffic to the listed services goes direct, and the server rule only catches clients that did not apply the routing rules.

### Contents

- Networks by AS (RIPE): VK, Yandex, banks and payment systems, government services, retail and marketplaces, apps, mobile operators' account portals. Prefixes come from RIPEstat at every daily build.
- Russian DDoS protection networks in front of the services above (Servicepipe, Qrator, StormWall, NGENIX and others) are included as networks, with false positives (see Limitations).
- Public clouds (Yandex Cloud, Selectel, Cloud.ru, MTS Cloud) are not included; cloud, colocation and server rental networks inside company ASes (for example VK Cloud in AS47764) are subtracted. Shared CDNs and hosting are covered by service domains only.
- Domains by category.
- Russian IP address lookup services, analytics trackers and the MAX messenger: same as the rest of the set, direct in the client, denied on the server if that rule is on.
- Foreign IP address lookup services: separate file, opt-in, client side only.

Each data row carries evidence and a check date. To propose a service see [CONTRIBUTING.md](CONTRIBUTING.md).

### Files and URLs

Built files live in the `release` branch (a single commit, replaced whenever the set changes); the file table above lists them. Plain lists and history are in `main`: `lists/*.txt` and [CHANGELOG.md](CHANGELOG.md).

- `domains.txt`, `checkers.txt`, `checkers-direct-only.txt` use the v2fly/domain-list-community syntax: `domain:example.ru` is the domain with all subdomains, `full:host.example.ru` is this host only. Bare names (the domain/host distinction is lost): `cut -d: -f2- domains.txt`.
- `ru-services.json` is a single object of flat lists, with no per-service or per-category breakdown: `fetched` (time of the last change of networks in the RIPEstat snapshot, not of the last check), `ipv4`, `ipv6` (CIDR lists), `domains`, `checkers`, `checkers-direct-only` (v2fly rules, as in the txt files).
- `manifest.json` holds `fetched`, counts and the sha256 and size of every file; `manifest.json.sig` is its signature.

```
https://raw.githubusercontent.com/pelmeni-routes/ru-services-lists/release/<file>
https://cdn.jsdelivr.net/gh/pelmeni-routes/ru-services-lists@release/<file>
```

### Updates

Builds run daily at 02:20 UTC and on every change of `data/` in `main`. The `release` branch is rewritten only when the set changes. The `status` branch holds one file, `last-build.txt`: the time of the last successful build and the `main` commit it was built from; it is updated by every build, also when the set is unchanged. raw.githubusercontent.com caches files for up to 5 minutes, jsDelivr for up to 12 hours.

`fetched` in `manifest.json` is the time the networks last changed, not the time of the last check: while the prefixes stay the same, it stays the same. A release has no "checked today" mark; when the set last changed is shown by [CHANGELOG.md](CHANGELOG.md) and the commit date of the `release` branch.

Safeguards against a broken release:

- a release without a signature is not published;
- if RIPEstat does not answer for an AS, its prefixes from the previous snapshot are kept for up to 7 days; from the 8th day the update stops entirely, and the release stays as it was until a maintainer steps in;
- if the set grows or shrinks by more than 20 %, publishing waits for a manual check.

### Verifying downloads

Every release is signed with an SSH key: `manifest.json.sig` signs `manifest.json` (`ssh-keygen -Y sign -n ru-services-lists`), and `manifest.json` holds the sha256 of every file. The public key is the `allowed_signers` file at the root of `main`:

```
ru-services-lists ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMOX6jpBJs4COLEjj3A+hGZg8KstVqjizjOSZvTc2tp6
```

Store the key locally once and compare it with `allowed_signers` in `main`; a key downloaded together with the files proves nothing. Check the manifest signature first, then the file's sha256 against the manifest, in a fresh `mktemp -d` directory: `ssh-keygen -Y verify -f allowed_signers -I ru-services-lists -n ru-services-lists -s manifest.json.sig < manifest.json`, then `sha256sum`. The commands and the `ru-services-fetch` script for cron are in «Проверка подлинности» above. Clients that download files themselves (sing-box, mihomo, Xray) do not check the signature; if you need the check there, serve them files from your own server after verifying.

### Examples

Configuration examples for nftables, sing-box, mihomo, Xray, Happ and MikroTik are above. The ones marked «сервер» (server) belong to the optional second option, denying outbound connections on a server.

- nftables: the update script downloads the file with `ru-services-fetch` (signature and sha256), then refuses the file if it has any line other than the table and set declarations, `flush set`, `add element`, networks and braces; only then it runs `nft -f`.
- MikroTik: the script downloads `ipv4.txt` and adds only lines shaped like `address/length`; the old list stays if the download fails. RouterOS cannot check the SSH signature. `/import` of `ru-services.rsc` runs the downloaded file as a RouterOS script with full rights: use it only if you trust the source and checked the file's signature.

### Limitations

- False positives: other sites behind the included DDoS protection and CDN networks go direct under the routing rules and are denied by the server rule if it is on. Report them with the "False positive" issue template.
- The set is incomplete: services on shared CDNs are listed by domain only, so a connection by address without a domain is not matched; new company networks, third-party SDKs and IP lookup services get in only after a check and the next build.
- Foreign IP address lookup services (ipify, ifconfig.me, checkip.amazonaws.com) are kept apart in `checkers-direct-only.txt` and are not part of the main set. Foreign geolocation services (ipapi.is, iplocate.io and others) are described in `data/checkers.tsv` but not released. Russian apps use them, but they are general-purpose services used by apps worldwide. Routed direct, they return the main link's address to every app on the device, and Cloudflare, AWS and the other owners see that address. It is the administrator's call, so the file is opt-in, client side only. Without it an app can see that Russian and foreign services return different addresses. These services are never denied on the server.

### Proposing changes

Report errors, false positives and new services as issues, send data changes as pull requests in the repository https://github.com/pelmeni-routes/ru-services-lists. Rules and the data format are in [CONTRIBUTING.md](CONTRIBUTING.md).

### Terms of use

1. Free for any purpose, including commercial, under the MIT license. If you redistribute the set or build your own on top of it, keep the `LICENSE` and `NOTICE` files. A link back to this repository is welcome.
2. No warranty. The set can be wrong both ways: miss networks of a service and include someone else's. Check the result on your side before turning a rule on for users. Whoever applies the set is responsible for applying it.
3. Before applying it on servers and routers, check the `manifest.json.sig` signature and the file checksums (see "Verifying downloads").
4. Fetch the files at most once an hour; once a day is enough. If you hand the set out to many devices, keep a copy of your own or fetch through jsDelivr instead of pointing every device at raw.githubusercontent.com.
5. File names, set names (`ru4`, `ru6`, `ru-services`) and tags (`ru-services`, `ru-checkers`) are stable. If any of them changes, the change is announced in the CHANGELOG in advance and the old name stays for at least 30 days.
6. The set is a list of addresses, not a permission of any kind. Do not use it to scan, load or attack the listed services.
7. Report errors and proposals through issues. Do not post personal data, your users' addresses or access keys in an issue.
8. Routing data comes from RIPE NCC and is subject to its terms; sources are listed in [NOTICE](NOTICE).

### License and sources

[MIT](LICENSE). Data sources and their terms are listed in [NOTICE](NOTICE).
