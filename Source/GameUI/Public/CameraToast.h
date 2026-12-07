#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

/**
 * Um aviso curto no alto da tela quando a câmera muda: o nome dela e, abaixo, se foi o diretor automático que a
 * escolheu. Aparece por ShowSeconds e some aos poucos. Só mostra: os cliques passam para o jogo.
 */
class GAMEUI_API SCameraToast : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SCameraToast) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

	/** Mostra o aviso de novo, do começo. Detail pode ficar vazio. */
	void Show(const FText& InTitle, const FText& InDetail);

	static constexpr float ShowSeconds = 2.0f;
	static constexpr float FadeSeconds = 0.5f;

private:
	FText Title;
	FText Detail;
	float Age = 1e6f; // s desde o último Show; começa escondido
};
