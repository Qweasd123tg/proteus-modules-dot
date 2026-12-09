# Опубликованный #0286: байты и дополнительные штатные проверки Config Builder

Dot `5d818bb1e24fb26e2e94dcf2fed2e1bd6915942a`, `coupling/ready/0286-core-share-config-builder-model-provider-projection.patch`. Независимо скачанный Git blob `31971046260dd800920d6cc7a680b95587edaf08`, 3619 Б, SHA-256 `2b46e522098a2f4c6340c40e41d623d5429d033dc2bf965f42849502971f100c`; побайтно совпадает с кандидатом Wave60 и проходит строгий обратный `git apply --index --check`. Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` +27, checkout и индекс `73d6795dbd8ca60853521b96eed75144c2752f25`; Cargo.lock Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`.

| Штатный тест, не повторявшийся с Wave60 | Результат |
|---|---:|
| `packs_group_tools_by_full_owner_and_keep_empty_and_inactive_exports`: идентичность владельца набора, пустые/неактивные экспорты | 1/1, 0,00 с |
| `route_config_builder_returns_editable_module_slots`: обычный HTTP-обработчик Config Builder, метаданные описи отдельно от реальной регистрации | 1/1, 0,50 с |
| `inherited_catalogue_and_external_roles_are_read_only`: унаследованный каталог, внешние роли и отказ без перезаписи | 1/1, 0,09 с |

3/3 новых, вместе с Wave60 — пять разных штатных сценариев на том же Core+27. Запущен ранее построенный ELF `c09690a1e2549f4b37dc9d4b9f10656fd37795f9830a90e6be777e5a03aa4e61`; локальные фикстуры, временные HOME/XDG. Не повторяли сборку, не запускали внешние провайдеры или полный suite; target и исходники не тронуты. Прямой счёт обращений к карте провайдера относится к отдельному синтетическому тесту.

**Место:** для тестов неизменённого дерева безопаснее оставить ELF и сравнить его SHA до/после, а не повторять линковку. В этом снимке workspace: 327 966 720 Б свободно, `/tmp` (tmpfs): 172 384 256 Б, текущий собственный ELF физически занимает 115 539 968 Б. Для будущей *необходимой* линковки единственный ранее проверенный здесь способ без массовой чистки: временно перенести именно свой проверенный ELF на другой mount, проверить SHA копии и снова измерить место. Оценка для этого снимка: ~443,5 МБ на workspace, ~56,8 МБ остаётся на tmpfs. Запас общий и может измениться; проверить доступную память для tmpfs, держать временные файлы линкера в текущем workspace target, не начинать при недостатке места и восстановить исходный ELF при сбое. В эту волну переносов и удалений не делали.

Контрольные суммы:
2b46e522098a2f4c6340c40e41d623d5429d033dc2bf965f42849502971f100c  published-0286.patch
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
1c6ca0d2dfe14aa18495f52dfb6f5d2a2e43c6659d072680f8552af7813fa2d4  inherited_catalogue_and_external_roles_are_read_only.log
40a78d6dc9b8d210f5e3547bb558c9ae6ed7ffd556d0a0a56194cd1558c3ccd4  packs_group_tools_by_full_owner_and_keep_empty_and_inactive_exports.log
4ac150b3cebff371c195cb52f9f79a61af7e56eb6569c2c6f6188f93fd8707d5  route_config_builder_returns_editable_module_slots.log
68e76d4f7f00065133c6a637dc54eb7996f5fd259686aab0ad7bd86ff40e67f9  space.log
