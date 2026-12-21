# 블록 간 매크로 활용

StataPilot에서 내장 예제 auto.dta를 연 상태로 위에서부터 실행합니다.

## 매크로 정의

```stata
local y price
local x weight
global controls "mpg i.foreign"
```

## 기초통계

```stata
summarize `y' `x'
```

## 회귀분석

```stata
regress `y' `x' $controls, vce(robust)
```

## 결과 해석

자동차 74대를 대상으로 추정한 모형의 결정계수는 0.4996입니다. 연비와 차량의 생산지 구분을 통제했을 때, 중량이 한 단위 더 큰 차량은 가격이 평균 3.465단위 높았습니다. 중량 계수의 강건 표준오차는 0.778입니다. 이 결과는 조건부 연관성을 나타냅니다.
