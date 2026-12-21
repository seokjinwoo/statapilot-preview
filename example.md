# 자동차 가격과 연비

Stata의 내장 자동차 자료로 가격과 중량의 관계를 살펴봅니다. 첫 블록은 현재 메모리에 있는 자료를 교체합니다.

## 1. 자료 불러오기

```stata
sysuse auto, clear
```

## 2. 기초통계

```stata
summarize price mpg weight
```

## 3. 회귀분석

연비와 중량을 설명변수로 사용하고 **강건 표준오차**를 계산합니다.

```stata
regress price mpg weight, vce(robust)
```

## 4. 산점도와 회귀선

아래 회귀선은 연비를 통제하지 않은 단순회귀 결과입니다.

```stata
twoway (scatter price weight, mcolor(navy)) (lfit price weight, lcolor(red)), title("자동차 무게와 가격") xtitle("무게(lb)") ytitle("가격(달러)")
```
