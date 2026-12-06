#pragma once

#include "CoreMinimal.h"
#include "Tasks/Task.h"
#include "Vehicle/AscentPlanner.h"
#include "Vehicle/PreflightReadout.h"

/**
 * As contas da tela de pré-voo, fora da linha de execução do jogo. A previsão do perfil escolhido (dois voos, uns
 * 20 ms) e a sugestão para a carga e a órbita escolhidas (uns 200 voos, divididos entre os núcleos) rodam em tarefas,
 * e o jogo só recolhe o resultado quando ele fica pronto: arrastar um ajuste nunca trava a imagem.
 *
 * A tela mostra sempre o último resultado pronto, e a conta seguinte já parte das escolhas mais recentes.
 */
class ORBITALVENTURES_API FPreflightPlanner
{
public:
	~FPreflightPlanner();

	/**
	 * Recolhe as contas prontas e pede as das escolhas atuais. Definition é o veículo já com a carga escolhida. Uma
	 * conta nova só começa quando a anterior termina: arrastando um ajuste, as contas acompanham o mais rápido que dá.
	 */
	void Update(const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& InSite, const Vehicle::FPreflightSettings& Settings);

	/**
	 * A última previsão pronta, ou nulo antes da primeira. Enquanto o jogador arrasta um ajuste, ela pode ser de um
	 * valor de alguns quadros atrás: é melhor que piscar "…" a cada quadro.
	 */
	const Vehicle::FAscentPrediction* GetPrediction() const { return bHasPrediction ? &Prediction : nullptr; }

	/** A última sugestão pronta, ou nulo antes da primeira. */
	const Vehicle::FAscentSuggestion* GetSuggestion() const { return bHasSuggestion ? &Suggestion : nullptr; }

	/** A sugestão pronta é a da carga e da órbita atuais: só então o perfil pode segui-la. */
	bool IsSuggestionCurrent() const { return bHasSuggestion && SuggestionKey == WantedSuggestion; }

	/** Nenhuma conta em andamento: a tela mostra o que as escolhas atuais dão. */
	bool IsIdle() const;

private:
	/** O que a previsão usa: a carga e o perfil inteiro. */
	struct FPredictionKey
	{
		double PayloadMass = -1.0;
		Vehicle::FAscentProfile Profile;
		bool operator==(const FPredictionKey& Other) const;
	};

	/** O que a sugestão usa: a carga e a órbita, mas não o perfil, que é o que ela procura. */
	struct FSuggestionKey
	{
		double PayloadMass = -1.0;
		double TargetAltitude = 0.0;
		double TargetInclination = 0.0;
		bool operator==(const FSuggestionKey& Other) const;
	};

	void Collect();

	FPredictionKey WantedPrediction;
	FPredictionKey RunningPrediction;
	UE::Tasks::TTask<Vehicle::FAscentPrediction> PredictionTask;
	Vehicle::FAscentPrediction Prediction;
	FPredictionKey PredictionKey;
	bool bHasPrediction = false;

	FSuggestionKey WantedSuggestion;
	FSuggestionKey RunningSuggestion;
	UE::Tasks::TTask<Vehicle::FAscentSuggestion> SuggestionTask;
	Vehicle::FAscentSuggestion Suggestion;
	FSuggestionKey SuggestionKey;
	bool bHasSuggestion = false;
	double SuggestionStartTime = 0.0; // s de relógio da máquina, para o log dizer quanto a busca levou
};
