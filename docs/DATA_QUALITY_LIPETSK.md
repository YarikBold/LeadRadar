# Аудит данных и квалификация лидов в Липецке

Снимок VK Maps Overpass от 30 ноября 2026 года. Отметка данных OSM — 07:52:05 UTC, запись снимка — 07:53:35 UTC. Охват — административная граница relation 1273067. Аудит охватывает все 3 123 канонические организации и связи с исходными записями. [Граница OSM](https://www.openstreetmap.org/relation/1273067)

## Общая статистика

| Показатель | Количество |
| --- | ---: |
| Получено объектов | 3 232 |
| Сохранено исходных записей | 3 127 |
| Канонических организаций | 3 123 |
| Без тега сайта | 1 944 |
| С тегом сайта | 1 179 |
| С тегом телефона | 1 167 |
| Без тега телефона | 1 956 |
| Рубрик OSM | 241 |

## Пересечения

| Признаки в OSM | Организации |
| --- | ---: |
| Без тега сайта и с телефоном | 60 |
| Без тега сайта и без телефона | 1 884 |
| Без тега сайта и с адресом | 503 |
| Без тега сайта, с телефоном и адресом | 37 |
| С тегом сайта и с телефоном | 1 107 |
| Без тега сайта, с телефоном и полным адресом | 37 |

## Кандидаты в лиды

**33 организации** удовлетворяют всем правилам. Для отбора требуются статус `NOT_TAGGED_IN_OSM`, заполненный тег телефона, полный адрес и отсутствие замечаний по имени, координатам и основной категории. Полный адрес — `addr:full` с номером либо улица или место плюс номер дома. Из 37 организаций с телефоном и полным адресом четыре отложены по правилу оценки категории. Критерии применяются в SQL. Отсутствие тега сайта не подтверждает отсутствие действующего сайта, а указанный телефон не подтверждает возможность связи.

| Округ | Всего | Кандидаты |
| --- | ---: | ---: |
| Левобережный округ | 175 | 4 |
| Советский округ | 1 313 | 10 |
| Правобережный округ | 666 | 6 |
| Октябрьский округ | 969 | 13 |

### Примеры

| Организация | Категория | Адрес | OSM |
| --- | --- | --- | --- |
| Бархат | `amenity=bar` | Депутатская улица, 92А | [node/4469893321](https://www.openstreetmap.org/node/4469893321) |
| Столовая "Злата" | `amenity=cafe` | проспект Победы, 47 | [node/4477430456](https://www.openstreetmap.org/node/4477430456) |
| Оживи | `amenity=cafe` | улица Зегеля, 1 | [node/6438399951](https://www.openstreetmap.org/node/6438399951) |
| Морковь | `amenity=cafe` | улица Валентины Терешковой, 35А | [node/9388820648](https://www.openstreetmap.org/node/9388820648) |
| Честная столовая | `amenity=cafe` | Ковалёва, 128 | [node/12923143924](https://www.openstreetmap.org/node/12923143924) |
| Очагъ | `amenity=cafe` | улица Гагарина, 107А | [way/406701993](https://www.openstreetmap.org/way/406701993) |

## Качество данных

| Проверка | Количество |
| --- | ---: |
| Пустые названия | 0 |
| Подозрительные названия по правилам | 0 |
| Некорректные координаты, включая точки вне границы | 0 |
| Основная категория не согласуется с тегами | 0 |
| Слишком общая основная категория | 29 |
| Государственные и общественные рубрики на отдельную оценку | 260 |
| Адрес отсутствует | 2 452 |
| Адрес неполный | 11 |
| Организации с распознанным форматом номера | 1 164 |
| Тег телефона указан, формат номера не распознан | 3 |
| Нормализованные номера у нескольких организаций | 95 |
| Организации, у которых есть повторяющийся номер | 818 |

Слишком общие рубрики — `shop=yes` (20), `office=yes` (7), `craft=yes` (1) и `healthcare=yes` (1). Тип организации по ним требует уточнения. Правило публичных и общественных рубрик служит для квалификации, поэтому такие записи могут быть корректно классифицированы в OSM. Проверка категории использует сохранённые теги, а ручная проверка отрасли остаётся отдельной задачей.

Для расчёта повторов исторический ответ VK Maps сверили с 3 127 сохранёнными объектами по составу, тегам, координатам и признаку телефона в каждой канонической группе. Внутри группы один номер учитывался один раз. Для сопоставления использовали цифры записей длиной от 10 цифр и приводили российский префикс `8` к `7` у 11-значных записей. В результатах остались только агрегаты.

### Дубликаты и филиалы

В текущем снимке сохранились четыре связи node–way. Они имеют одинаковый адрес и категорию, а расстояния между точками составляют от 0,7 до 12 м.

| Название | Источник | Каноническая запись | Расстояние, м |
| --- | --- | --- | ---: |
| Детский сад №31 | [way/248186134](https://www.openstreetmap.org/way/248186134) | [node/3500025577](https://www.openstreetmap.org/node/3500025577) | 6,0 |
| Дом культуры пос. 10 шахта | [way/253855517](https://www.openstreetmap.org/way/253855517) | [node/3499919124](https://www.openstreetmap.org/node/3499919124) | 7,9 |
| Шинторг | [way/262097596](https://www.openstreetmap.org/way/262097596) | [node/8321388448](https://www.openstreetmap.org/node/8321388448) | 12,0 |
| Боравто Викинги | [way/448917074](https://www.openstreetmap.org/way/448917074) | [node/12458524968](https://www.openstreetmap.org/node/12458524968) | 0,7 |

Три дополнительные пары имеют одинаковое нормализованное имя и общую рубрику на расстоянии до 25 м. В снимке они остаются отдельными записями. Пар с relation по этому правилу не найдено.

| Название | Объект A | Объект B | Адреса A и B |
| --- | --- | --- | --- |
| Toyota | [way/536198740](https://www.openstreetmap.org/way/536198740) | [node/5194956962](https://www.openstreetmap.org/node/5194956962) | улица Юных Натуралистов, 18Б / улица Юных Натуралистов, 18 |
| Детская поликлиника №4 | [way/108239954](https://www.openstreetmap.org/way/108239954) | [node/6350693050](https://www.openstreetmap.org/node/6350693050) | улица Филипченко, 5 / — |
| Магнит | [node/6046898489](https://www.openstreetmap.org/node/6046898489) | [way/129824977](https://www.openstreetmap.org/way/129824977) | — / улица Доватора, 7А |

Toyota имеет различающиеся номера домов. У двух оставшихся пар один из адресов отсутствует. Эти сигналы требуют проверки и не служат основанием для объединения. При новых импортах все разные OSM ID остаются раздельными.

## Распределение по категориям

Одна организация может входить в несколько рубрик. Сумма по рубрикам отражает число назначений категорий.

| Рубрика OSM | Организации |
| --- | ---: |
| `shop=outpost` | 342 |
| `shop=supermarket` | 221 |
| `amenity=pharmacy` | 147 |
| `healthcare=pharmacy` | 119 |
| `shop=clothes` | 115 |
| `amenity=cafe` | 114 |
| `shop=convenience` | 88 |
| `amenity=kindergarten` | 81 |
| `amenity=bank` | 74 |
| `amenity=fast_food` | 73 |
| `shop=alcohol` | 69 |
| `amenity=school` | 67 |
| `office=government` | 64 |
| `amenity=fuel` | 51 |
| `shop=mobile_phone` | 51 |
| `shop=beauty` | 50 |
| `shop=hairdresser` | 50 |
| `amenity=restaurant` | 47 |
| `amenity=doctors` | 43 |
| `amenity=post_office` | 43 |
| `office=company` | 37 |
| `shop=mall` | 36 |
| `shop=electronics` | 35 |
| `shop=furniture` | 35 |
| `amenity=clinic` | 34 |
| `shop=car_parts` | 34 |
| `office=telecommunication` | 32 |
| `shop=doityourself` | 30 |
| `shop=shoes` | 30 |
| `shop=car_repair` | 29 |
| `shop=jewelry` | 29 |
| `amenity=bar` | 27 |
| `amenity=hospital` | 27 |
| `amenity=dentist` | 26 |
| `shop=hardware` | 25 |
| `healthcare=clinic` | 23 |
| `healthcare=laboratory` | 23 |
| `leisure=sports_centre` | 23 |
| `shop=car` | 23 |
| `shop=cosmetics` | 23 |
| `amenity=pub` | 22 |
| `shop=butcher` | 20 |
| `shop=yes` | 20 |
| `healthcare=dentist` | 19 |
| `shop=bakery` | 19 |
| `shop=kiosk` | 18 |
| `tourism=hotel` | 18 |
| `shop=florist` | 17 |
| `shop=variety_store` | 17 |
| `amenity=college` | 16 |
| `shop=chemist` | 16 |
| `leisure=fitness_centre` | 15 |
| `office=insurance` | 15 |
| `office=logistics` | 14 |
| `amenity=car_wash` | 13 |
| `healthcare=doctor` | 13 |
| `shop=optician` | 13 |
| `shop=pet` | 13 |
| `amenity=community_centre` | 12 |
| `shop=newsagent` | 12 |
| `amenity=ice_cream` | 11 |
| `amenity=library` | 10 |
| `shop=books` | 10 |
| `shop=confectionery` | 9 |
| `shop=stationery` | 9 |
| `shop=toys` | 9 |
| `shop=travel_agency` | 9 |
| `tourism=museum` | 9 |
| `amenity=parking` | 8 |
| `amenity=training` | 8 |
| `shop=funeral_directors` | 8 |
| `shop=power_tools` | 8 |
| `shop=water_filter` | 8 |
| `amenity=driving_school` | 7 |
| `amenity=parcel_locker` | 7 |
| `amenity=theatre` | 7 |
| `amenity=university` | 7 |
| `craft=photographer` | 7 |
| `healthcare=hospital` | 7 |
| `office=yes` | 7 |
| `shop=appliance` | 7 |
| `shop=baby_goods` | 7 |
| `shop=pawnbroker` | 7 |
| `shop=sports` | 7 |
| `tourism=attraction` | 7 |
| `amenity=arts_centre` | 6 |
| `amenity=nightclub` | 6 |
| `amenity=veterinary` | 6 |
| `shop=greengrocer` | 6 |
| `shop=tyres` | 6 |
| `office=financial_advisor` | 5 |
| `office=lawyer` | 5 |
| `shop=bicycle` | 5 |
| `shop=bookmaker` | 5 |
| `shop=coffee` | 5 |
| `shop=computer` | 5 |
| `shop=curtain` | 5 |
| `shop=doors` | 5 |
| `shop=e-cigarette` | 5 |
| `shop=hearing_aids` | 5 |
| `shop=houseware` | 5 |
| `shop=lottery` | 5 |
| `shop=medical_supply` | 5 |
| `shop=money_lender` | 5 |
| `amenity=marketplace` | 4 |
| `amenity=music_school` | 4 |
| `amenity=studio` | 4 |
| `craft=electronics_repair` | 4 |
| `leisure=amusement_arcade` | 4 |
| `leisure=stadium` | 4 |
| `office=educational_institution` | 4 |
| `office=energy_supplier` | 4 |
| `office=estate_agent` | 4 |
| `office=ngo` | 4 |
| `shop=bathroom_furnishing` | 4 |
| `shop=dry_cleaning` | 4 |
| `shop=pastry` | 4 |
| `shop=seafood` | 4 |
| `shop=sewing` | 4 |
| `shop=tailor` | 4 |
| `shop=tiles` | 4 |
| `shop=trade` | 4 |
| `amenity=cinema` | 3 |
| `amenity=social_facility` | 3 |
| `leisure=sauna` | 3 |
| `office=advertising_agency` | 3 |
| `shop=bag` | 3 |
| `shop=department_store` | 3 |
| `shop=electrical` | 3 |
| `shop=fabric` | 3 |
| `shop=farm` | 3 |
| `shop=garden_centre` | 3 |
| `shop=gift` | 3 |
| `shop=lighting` | 3 |
| `shop=nutrition_supplements` | 3 |
| `shop=outdoor` | 3 |
| `shop=perfumery` | 3 |
| `shop=radiotechnics` | 3 |
| `shop=tea` | 3 |
| `shop=tobacco` | 3 |
| `amenity=bus_station` | 2 |
| `amenity=food_court` | 2 |
| `amenity=hookah_lounge` | 2 |
| `amenity=internet_cafe` | 2 |
| `amenity=public_building` | 2 |
| `amenity=public_service` | 2 |
| `amenity=taxi` | 2 |
| `amenity=vehicle_inspection` | 2 |
| `amenity=vending_machine` | 2 |
| `craft=tailor` | 2 |
| `healthcare=alternative` | 2 |
| `healthcare=birthing_centre` | 2 |
| `industrial=depot` | 2 |
| `leisure=beach_resort` | 2 |
| `leisure=resort` | 2 |
| `leisure=track` | 2 |
| `office=association` | 2 |
| `office=political_party` | 2 |
| `office=property_management` | 2 |
| `office=religion` | 2 |
| `shop=bed` | 2 |
| `shop=craft` | 2 |
| `shop=dairy` | 2 |
| `shop=deli` | 2 |
| `shop=fashion_accessories` | 2 |
| `shop=fishing` | 2 |
| `shop=flooring` | 2 |
| `shop=hunting` | 2 |
| `shop=ice_cream` | 2 |
| `shop=leather` | 2 |
| `shop=model` | 2 |
| `shop=party` | 2 |
| `shop=religion` | 2 |
| `shop=second_hand` | 2 |
| `shop=telecommunication` | 2 |
| `amenity=blood_bank` | 1 |
| `amenity=boat_rental` | 1 |
| `amenity=childcare` | 1 |
| `amenity=customs` | 1 |
| `amenity=driver_training` | 1 |
| `amenity=language_school` | 1 |
| `amenity=money_transfer` | 1 |
| `amenity=public_bath` | 1 |
| `amenity=ranger_station` | 1 |
| `amenity=rescue_station` | 1 |
| `amenity=water_point` | 1 |
| `club=youth_movement` | 1 |
| `craft=brewery` | 1 |
| `craft=handicraft` | 1 |
| `craft=hvac` | 1 |
| `craft=metal_construction` | 1 |
| `craft=plumber` | 1 |
| `craft=stonemason` | 1 |
| `craft=window_construction` | 1 |
| `craft=yes` | 1 |
| `healthcare=blood_donation` | 1 |
| `healthcare=yes` | 1 |
| `industrial=concrete_plant` | 1 |
| `industrial=factory` | 1 |
| `leisure=bowling_alley` | 1 |
| `leisure=escape_game` | 1 |
| `leisure=fishing` | 1 |
| `leisure=swimming_pool` | 1 |
| `office=3, 6, 7, 8` | 1 |
| `office=construction_company` | 1 |
| `office=designer` | 1 |
| `office=financial` | 1 |
| `office=newspaper` | 1 |
| `office=physician` | 1 |
| `office=union` | 1 |
| `shop=anime` | 1 |
| `shop=antiques` | 1 |
| `shop=art` | 1 |
| `shop=beverages` | 1 |
| `shop=chocolate` | 1 |
| `shop=clock` | 1 |
| `shop=construction_products` | 1 |
| `shop=copyshop` | 1 |
| `shop=erotic` | 1 |
| `shop=frame` | 1 |
| `shop=games` | 1 |
| `shop=glaziery` | 1 |
| `shop=groundskeeping` | 1 |
| `shop=household_linen` | 1 |
| `shop=interior_decoration` | 1 |
| `shop=kitchen` | 1 |
| `shop=laundry` | 1 |
| `shop=locksmith` | 1 |
| `shop=motorcycle` | 1 |
| `shop=paint` | 1 |
| `shop=pet_grooming` | 1 |
| `shop=repair` | 1 |
| `shop=security` | 1 |
| `shop=shoe_repair` | 1 |
| `shop=ticket` | 1 |
| `shop=truck` | 1 |
| `shop=watches` | 1 |
| `shop=weapons` | 1 |
| `shop=wholesale` | 1 |
| `tourism=motel` | 1 |
| `tourism=zoo` | 1 |

Данные © OpenStreetMap contributors, ODbL 1.0. [Атрибуция и лицензия](https://www.openstreetmap.org/copyright)
