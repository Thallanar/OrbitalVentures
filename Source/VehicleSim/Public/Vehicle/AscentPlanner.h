#pragma once

#include <functional>

#include "Vehicle/Guidance.h"
#include "Vehicle/LaunchSimulation.h"
#include "Vehicle/VehicleDef.h"
#include "Vehicle/VehicleSimApi.h"

// O planejamento da subida, na tela de pré-voo. A previsão não é uma fórmula à parte: é o próprio voo, simulado do
// começo ao fim com os mesmos passos que o jogo vai executar (um voo leva cerca de 10 ms). A sugestão procura, entre
// muitos perfis, o que chega à órbita com mais folga.
namespace Vehicle
{
	/** O que um perfil de subida dá, simulado antes do voo. */
	struct FAscentPrediction
	{
		EFlightOutcome Outcome = EFlightOutcome::InFlight;
		double EndTime = 0.0;            // s: a inserção em órbita, ou o instante da falha
		double DeltaVMargin = 0.0;       // m/s que sobram no veículo depois da inserção
		double PeakDynamicPressure = 0.0; // Pa, o max-Q
		double ApoapsisAltitude = 0.0;   // m, na inserção
		double PeriapsisAltitude = 0.0;  // m, na inserção
		double Inclination = 0.0;        // rad, a que o plano de lançamento realmente tem
		bool bInclinationReachable = true;
		/**
		 * rad: quanto o último estágio gira nos primeiros 30 s depois de acender. Pequeno quando o estágio de baixo
		 * entrega o de cima já na direção que a guiagem quer; grande quando a guiagem precisa corrigir a trajetória.
		 */
		double UpperStageTurn = 0.0;
		/** O mesmo voo perdendo um motor do 1º estágio logo depois da decolagem, um requisito do GDD. */
		EFlightOutcome EngineOutOutcome = EFlightOutcome::InFlight;
		bool bEngineOutChecked = false; // só se confere quando o voo nominal chega à órbita
	};

	/** O instante e o tamanho da falha que a previsão usa para conferir a margem: um motor, 1 s depois da partida. */
	inline constexpr double PlannerEngineOutTime = 1.0;

	/** Quanto tempo depois da ignição do último estágio a previsão mede o giro dele. */
	inline constexpr double PlannerUpperStageTurnWindow = 30.0;

	/** Simula o voo até a inserção ou a falha e, se ele chegar à órbita, simula também a perda de um motor. */
	VEHICLESIM_API FAscentPrediction PredictAscent(const FVehicleDef& Definition, const FLaunchSite& Site, const FAscentProfile& Profile);

	/**
	 * Executa Body(0) ... Body(Count - 1), em qualquer ordem e possivelmente em paralelo. A Unreal passa o
	 * ParallelFor dela; vazio, a sugestão roda os voos um depois do outro.
	 */
	using FPlannerParallelFor = std::function<void(int Count, const std::function<void(int Index)>& Body)>;

	struct FAscentSuggestion
	{
		FAscentProfile Profile;
		FAscentPrediction Prediction;
		bool bReachesOrbit = false;  // algum perfil chega à órbita com esta carga e este alvo
		int SimulatedFlights = 0;
	};

	/**
	 * O melhor perfil para o veículo, o sítio e a órbita alvo de Base: a altura de início do giro, a taxa do tombo
	 * e a agressividade. Base fornece a órbita e o limite de aceleração, que não mudam.
	 *
	 * Entre os perfis que chegam à órbita, vence o de maior nota: o Δv que sobra, menos uma penalidade pelo giro do
	 * último estágio na ignição. Um perfil que sobrevive à perda de um motor na decolagem vence qualquer um que não
	 * sobreviva. Se nenhum chega à órbita, a sugestão devolve Base, com bReachesOrbit falso.
	 */
	VEHICLESIM_API FAscentSuggestion SuggestAscentProfile(const FVehicleDef& Definition, const FLaunchSite& Site,
		const FAscentProfile& Base, const FPlannerParallelFor& ParallelFor = {});

	/** m/s de Δv que a sugestão troca por 1° a menos de giro do último estágio. */
	inline constexpr double PlannerTurnPenaltyPerDegree = 5.0;
}
