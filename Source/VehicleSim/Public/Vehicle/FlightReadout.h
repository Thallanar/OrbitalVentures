#pragma once

#include <limits>

#include <cstdint>
#include <string>
#include <vector>

#include "Vehicle/LaunchSimulation.h"
#include "Vehicle/VehicleSimApi.h"

// O que os consoles da sala de controle mostram: o estado da simulação já formatado em português e
// classificado em nominal, atenção e falha. A interface só desenha; toda decisão de texto e cor fica aqui,
// testada fora do motor. Os textos são UTF-8.
namespace Vehicle
{
	/** Verde, âmbar e vermelho da sala de controle; inativo é a leitura que não se aplica agora. */
	enum class EReadoutStatus : uint8_t
	{
		Inactive,
		Nominal,
		Caution,
		Warning,
	};

	struct FReadoutLine
	{
		std::string Label;
		std::string Value;
		std::string Unit;
		EReadoutStatus Status = EReadoutStatus::Nominal;
		double Fraction = -1.0; // 0..1 desenha uma barra sob a linha; negativo = sem barra
	};

	struct FReadoutPanel
	{
		std::string Title;
		std::vector<FReadoutLine> Lines;
	};

	struct FReadoutEvent
	{
		std::string Clock;
		std::string Text;
		EReadoutStatus Status = EReadoutStatus::Nominal;
	};

	struct FFlightReadout
	{
		std::string VehicleName;
		std::string SiteName;
		std::string Clock;     // relógio da missão, T+HH:MM:SS
		std::string PhaseText;
		std::string WarpText;
		std::string StatusText;
		EReadoutStatus Status = EReadoutStatus::Inactive;
		std::string Notice;    // instrução para o jogador; vazio = nada a dizer
		std::vector<FReadoutPanel> Panels;
		std::vector<FReadoutEvent> Events; // em ordem cronológica
	};

	/** Fração do limite estrutural a partir da qual a pressão dinâmica fica em atenção. */
	inline constexpr double ReadoutDynamicPressureCaution = 0.8;

	/** Pressão dinâmica contra o limite da estrutura. Sem limite (MaxDynamicPressure <= 0), é sempre nominal. */
	VEHICLESIM_API EReadoutStatus ClassifyDynamicPressure(double DynamicPressure, double MaxDynamicPressure);

	/** Motores acesos contra os do estágio. Fora da queima, a leitura fica inativa. */
	VEHICLESIM_API EReadoutStatus ClassifyEngines(int ActiveEngines, int StageEngines, bool bPowered);

	/** T+HH:MM:SS, com o segundo truncado como num relógio. Tempos negativos viram T−. */
	VEHICLESIM_API std::string FormatMissionClock(double Time);

	/** Número com vírgula decimal, como se escreve em português. */
	VEHICLESIM_API std::string FormatDecimal(double Value, int Decimals);

	/**
	 * Leitura completa. Antes do lançamento, bLaunched = false mostra o veículo parado na plataforma. Durante a
	 * contagem final, SecondsToLaunch (finito e não negativo) põe o relógio em T− e a fase em contagem final.
	 */
	VEHICLESIM_API FFlightReadout BuildFlightReadout(const FLaunchSimulation& Simulation, bool bLaunched, double TimeWarp,
		double SecondsToLaunch = std::numeric_limits<double>::infinity());
}
