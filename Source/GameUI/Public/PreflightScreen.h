#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"
#include "Vehicle/PreflightReadout.h"
#include "Widgets/SCompoundWidget.h"

class SVerticalBox;

/** O que a tela de pré-voo mostra a cada quadro: as escolhas atuais e a leitura delas. */
struct FPreflightView
{
	Vehicle::FPreflightSettings Settings;
	Vehicle::FPreflightReadout Readout;
};

/**
 * A tela de pré-voo, por cima da plataforma: à esquerda, a missão (carga e órbita) e o perfil de subida, em
 * controles deslizantes; à direita, o voo previsto para essas escolhas e o que o perfil sugerido daria. A previsão
 * acompanha cada ajuste, sem botão de calcular. O botão do rodapé, ou Espaço, confirma e inicia a contagem final.
 *
 * Só desenha e repassa: limites, passos, textos e cores vêm de Vehicle::GetPreflightField e
 * Vehicle::BuildPreflightReadout, testadas fora do motor.
 */
class GAMEUI_API SPreflightScreen : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SPreflightScreen) {}
		SLATE_ARGUMENT(Vehicle::FLaunchSite, Site)
		/** Chamada a cada quadro para obter as escolhas e a leitura atuais. */
		SLATE_ARGUMENT(TFunction<FPreflightView()>, Source)
		/** O jogador mexeu num ajuste. */
		SLATE_ARGUMENT(TFunction<void(const Vehicle::FPreflightSettings&)>, OnSettingsChanged)
		/** O jogador confirmou: hora da contagem final. */
		SLATE_ARGUMENT(TFunction<void()>, OnConfirm)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

	/** Quantas linhas cada painel da previsão reserva; as que sobram ficam escondidas. */
	static constexpr int32 MaxPanelLines = 8;

private:
	TSharedRef<SWidget> MakeHeader();
	TSharedRef<SWidget> MakeSettingsColumn();
	TSharedRef<SWidget> MakeField(Vehicle::EPreflightField Field);
	TSharedRef<SWidget> MakeFollowSuggestion();
	TSharedRef<SWidget> MakePredictionPanel(int32 PanelIndex);
	TSharedRef<SWidget> MakePanelLine(int32 PanelIndex, int32 LineIndex);
	TSharedRef<SWidget> MakeFooter();

	const Vehicle::FReadoutLine* FindLine(int32 PanelIndex, int32 LineIndex) const;
	void ChangeField(Vehicle::EPreflightField Field, float DisplayValue);

	Vehicle::FLaunchSite Site;
	TFunction<FPreflightView()> Source;
	TFunction<void(const Vehicle::FPreflightSettings&)> OnSettingsChanged;
	TFunction<void()> OnConfirm;
	FPreflightView View;
};
