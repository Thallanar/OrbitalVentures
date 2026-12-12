#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"
#include "Widgets/SCompoundWidget.h"

/** O que a barra da data mostra: a data e a velocidade do relógio, e o tempo do dia. */
struct FDateBarView
{
	FText Date;      // "15/03/2026"
	FText Speed;     // "Pausa", "1×", "2×", "4×"
	FText Weather;   // "Chuva · 3 m/s de leste"
	bool bPaused = false;
};

/**
 * A barra da data, no alto e ao centro da tela, fora do voo: o dia do jogo, a velocidade do relógio (P pausa; 1,
 * 2 e 3 escolhem 1×, 2× e 4×) e o tempo do dia. Só mostra: os textos vêm do jogo a cada quadro.
 */
class GAMEUI_API SDateBar : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SDateBar) {}
		SLATE_ARGUMENT(TFunction<FDateBarView()>, Source)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

private:
	TFunction<FDateBarView()> Source;
	FDateBarView View;
};
