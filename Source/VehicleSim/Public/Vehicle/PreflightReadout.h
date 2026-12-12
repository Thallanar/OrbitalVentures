#pragma once

#include <string>
#include <vector>

#include "Vehicle/AscentPlanner.h"
#include "Vehicle/FlightReadout.h"
#include "Vehicle/VehicleSimApi.h"
#include "Weather/Weather.h"

// A tela de pré-voo: o que o jogador escolhe antes da contagem e o que a previsão diz dessa escolha. Como nos
// consoles, toda decisão de texto, cor e limite fica aqui, testada fora do motor; a interface só desenha. Textos UTF-8.
namespace Vehicle
{
	/** As escolhas do jogador, nas unidades da simulação (kg, m, rad, rad/s). */
	struct FPreflightSettings
	{
		double PayloadMass = 10000.0;
		FAscentProfile Profile;
		/** Ligado, o perfil acompanha a sugestão a cada mudança da carga ou da órbita. Mexer no perfil desliga. */
		bool bFollowSuggestion = true;
	};

	/** Os ajustes da tela, na ordem em que aparecem. */
	enum class EPreflightField : uint8_t
	{
		Payload,
		TargetAltitude,
		TargetInclination,
		PitchoverAltitude,
		PitchoverRate,
		Aggressiveness,
	};

	inline constexpr int PreflightFieldCount = 6;

	/** Os limites de um ajuste, nas unidades que o jogador lê (t, km, graus, m, graus/s). */
	struct FPreflightRange
	{
		double Min = 0.0;
		double Max = 1.0;
		double Step = 0.1;
		int Decimals = 1;
	};

	struct FPreflightFieldInfo
	{
		std::string Label;
		std::string Unit;
		FPreflightRange Range;
		bool bProfile = false; // faz parte do perfil de subida, e não da missão
	};

	/** Nome, unidade e limites de um ajuste. A inclinação começa na latitude do sítio: abaixo dela, só com manobra de plano. */
	VEHICLESIM_API FPreflightFieldInfo GetPreflightField(EPreflightField Field, const FLaunchSite& Site);

	/** O valor de um ajuste na unidade que o jogador lê. */
	VEHICLESIM_API double GetPreflightValue(const FPreflightSettings& Settings, EPreflightField Field);

	/**
	 * Muda um ajuste, dado na unidade que o jogador lê, preso aos limites e ao passo. Mexer num ajuste do perfil
	 * desliga o acompanhamento da sugestão.
	 */
	VEHICLESIM_API void SetPreflightValue(FPreflightSettings& Settings, EPreflightField Field, double DisplayValue, const FLaunchSite& Site);

	/** As escolhas iniciais: a carga padrão, órbita de 200 km a leste e o perfil afinado à mão. */
	VEHICLESIM_API FPreflightSettings MakeDefaultPreflightSettings(const FLaunchSite& Site, double PayloadMass);

	/** Abaixo disso, o Δv que sobra fica em atenção: é a reserva para a dispersão de um voo real. */
	inline constexpr double PreflightDeltaVCaution = 150.0; // m/s
	/** Acima disso, o giro do último estágio na ignição fica em atenção. */
	inline constexpr double PreflightUpperStageTurnCaution = 10.0; // graus

	struct FPreflightReadout
	{
		std::string Title;  // veículo, carga e sítio
		std::string Verdict; // o resumo da previsão, numa linha
		EReadoutStatus VerdictStatus = EReadoutStatus::Inactive;
		std::vector<FReadoutPanel> Panels; // a previsão e a sugestão
		std::vector<std::string> FieldValues;    // o valor de cada ajuste, formatado, na ordem de EPreflightField
		std::vector<std::string> FieldSuggested; // o valor sugerido, ou vazio quando não há sugestão para o ajuste
		std::string Notice; // instrução para o jogador
	};

	/**
	 * Leitura da tela. Prediction é a do perfil escolhido; Suggestion, a da carga e da órbita escolhidas. Os
	 * ponteiros nulos querem dizer que a conta ainda não terminou.
	 */
	/**
	 * O painel do tempo: a previsão dos próximos dias (o primeiro é o dia do lançamento), com a chance de o tempo
	 * permitir lançar, a chance de chuva e o vento, contra os limites do veículo. Verde acima de 70%, atenção acima de
	 * 40%, vermelho abaixo.
	 */
	VEHICLESIM_API FReadoutPanel BuildWeatherPanel(const std::vector<Weather::FForecast>& Days, const Weather::FLaunchWeatherLimits& Limits);

	VEHICLESIM_API FPreflightReadout BuildPreflightReadout(const FVehicleDef& Definition, const FLaunchSite& Site,
		const FPreflightSettings& Settings, const FAscentPrediction* Prediction, const FAscentSuggestion* Suggestion);
}
