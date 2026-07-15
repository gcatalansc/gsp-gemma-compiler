# Compiled Failure Breakdown

Este reporte agrupa fallos de compiled y graph-compiled por etapa de la pipeline.

| reason | traduccion |
| --- | --- |
| not_retrieved | no recuperado |
| retrieved_not_extracted | recuperado pero no extraido |
| extracted_not_selected | extraido pero no seleccionado |
| selected_not_answered | seleccionado pero no respondido |
| answered_not_cited | respondido pero no citado |
| unsupported_answered | respondido sin soporte |

## By Mode

| mode | not_retrieved | retrieved_not_extracted | extracted_not_selected | selected_not_answered | answered_not_cited | unsupported_answered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| compiled | 0 | 15 | 87 | 0 | 0 | 4 |
| graph-compiled | 0 | 0 | 0 | 0 | 0 | 0 |

## By Category

| category | mode | not_retrieved | retrieved_not_extracted | extracted_not_selected | selected_not_answered | answered_not_cited | unsupported_answered |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| development | compiled | 0 | 15 | 87 | 0 | 0 | 4 |
| development | graph-compiled | 0 | 0 | 0 | 0 | 0 | 0 |

## By Difficulty

| difficulty | mode | not_retrieved | retrieved_not_extracted | extracted_not_selected | selected_not_answered | answered_not_cited | unsupported_answered |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| hard | compiled | 0 | 15 | 87 | 0 | 0 | 4 |
| hard | graph-compiled | 0 | 0 | 0 | 0 | 0 | 0 |

## By Question

| question | mode | category | difficulty | quality | unit coverage | failures |
| --- | --- | --- | --- | ---: | ---: | --- |
| noisy-natural-q01 | compiled | development | hard | 0.691429 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=4 |
| noisy-natural-q02 | compiled | development | hard | 0.732143 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=3 |
| noisy-natural-q03 | compiled | development | hard | 0.707143 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=3, unsupported_answered=1 |
| noisy-natural-q04 | compiled | development | hard | 0.864286 | 1.0 | extracted_not_selected=1 |
| noisy-natural-q05 | compiled | development | hard | 0.752381 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=5 |
| noisy-natural-q06 | compiled | development | hard | 0.765585 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=2, unsupported_answered=1 |
| noisy-natural-q07 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q08 | compiled | development | hard | 0.727143 | 1.0 | extracted_not_selected=4 |
| noisy-natural-q09 | compiled | development | hard | 0.857143 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=3 |
| noisy-natural-q10 | compiled | development | hard | 0.485714 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=5, unsupported_answered=1 |
| noisy-natural-q11 | compiled | development | hard | 0.725893 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=3 |
| noisy-natural-q12 | compiled | development | hard | 0.737143 | 1.0 | extracted_not_selected=4 |
| noisy-natural-q13 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q14 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q15 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q16 | compiled | development | hard | 0.648214 | 1.0 | extracted_not_selected=6 |
| noisy-natural-q17 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q18 | compiled | development | hard | 0.752381 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=5 |
| noisy-natural-q19 | compiled | development | hard | 0.7 | 1.0 | retrieved_not_extracted=1, extracted_not_selected=6 |
| noisy-natural-q20 | compiled | development | hard | 0.680357 | 1.0 | extracted_not_selected=3, unsupported_answered=1 |
