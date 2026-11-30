#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"
#include "Vehicle/FlightReadout.h"
#include "Widgets/SCompoundWidget.h"

/**
 * Consoles de telemetria da sala de controle, desenhados por cima da imagem do voo: barra de missão no topo,
 * painéis de leitura nas laterais e o registro de eventos. Só desenha: textos e cores vêm prontos de
 * Vehicle::BuildFlightReadout, testada fora do motor.
 *
 * A árvore de widgets é montada uma vez e só refeita quando a forma da leitura muda (outro número de linhas ou
 * de eventos); a cada quadro, os textos e as cores são lidos da leitura atual.
 */
class GAMEUI_API SFlightConsoles : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SFlightConsoles) {}
		/** Chamada a cada quadro para obter a leitura atual. */
		SLATE_ARGUMENT(TFunction<Vehicle::FFlightReadout()>, Source)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

	/** Quantos eventos, os mais recentes, o registro mostra. */
	static constexpr int32 MaxVisibleEvents = 12;

private:
	void RebuildLayout();
	TSharedRef<SWidget> MakeHeader();
	TSharedRef<SWidget> MakePanel(int32 PanelIndex);
	TSharedRef<SWidget> MakeLine(int32 PanelIndex, int32 LineIndex);
	TSharedRef<SWidget> MakeEventsPanel();
	TSharedRef<SWidget> MakeNotice();

	const Vehicle::FReadoutLine* FindLine(int32 PanelIndex, int32 LineIndex) const;
	const Vehicle::FReadoutEvent* FindVisibleEvent(int32 VisibleIndex) const;
	TArray<int32> ComputeLayoutShape() const;

	TFunction<Vehicle::FFlightReadout()> Source;
	Vehicle::FFlightReadout Readout;
	TArray<int32> LayoutShape;
};
