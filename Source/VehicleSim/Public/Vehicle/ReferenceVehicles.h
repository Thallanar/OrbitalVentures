#pragma once

// Veículo e sítios de referência, usados pelos testes, pelo LaunchSim e pela Unreal enquanto não existem
// dados de peças editáveis. Números inspirados em um lançador real de dois estágios de querosene e
// oxigênio líquido, com nomes fictícios.

#include "Orbital/MathUtil.h"
#include "Vehicle/Guidance.h"
#include "Vehicle/VehicleDef.h"

namespace ReferenceVehicles
{
	inline Vehicle::FEngineDef MakeBoosterEngine()
	{
		return {.Name = "Harrier-1", .VacuumThrust = 914e3, .VacuumIsp = 311.0, .SeaLevelIsp = 282.0, .MinThrottle = 0.4};
	}

	inline Vehicle::FEngineDef MakeVacuumEngine()
	{
		return {.Name = "Harrier-1 Vac", .VacuumThrust = 981e3, .VacuumIsp = 348.0, .SeaLevelIsp = 150.0, .MinThrottle = 0.4};
	}

	inline Vehicle::FVehicleDef MakeKestrel9(double PayloadMass)
	{
		Vehicle::FVehicleDef Vehicle;
		Vehicle.Name = "Kestrel 9";
		Vehicle.Stages.push_back({.Name = "Kestrel 9 - estagio 1", .DryMass = 25600.0, .PropellantMass = 395700.0,
			.EngineCount = 9, .Engine = MakeBoosterEngine(), .Diameter = 3.66, .Length = 41.2});
		Vehicle.Stages.push_back({.Name = "Kestrel 9 - estagio 2", .DryMass = 3900.0, .PropellantMass = 92670.0,
			.EngineCount = 1, .Engine = MakeVacuumEngine(), .Diameter = 3.66, .Length = 12.6});
		Vehicle.PayloadMass = PayloadMass;
		Vehicle.FairingMass = 1900.0;
		Vehicle.FairingLength = 13.1;
		Vehicle.FairingJettisonAltitude = 110e3;
		Vehicle.MaxDynamicPressure = 60e3;
		Vehicle.MaxAttitudeRate = Orbital::DegToRad(2.0); // lançadores reais giram poucos graus por segundo
		Vehicle.MaxAttitudeAcceleration = Orbital::DegToRad(0.5); // leva 4 s para chegar a 2°/s, e 4 s para parar
		return Vehicle;
	}

	/**
	 * Plataforma do VLS no Centro de Lançamento de Alcântara (2°19′04″S, 44°22′04″W): o sítio inicial do jogo.
	 * A altura é a do terreno do Cesium World Terrain nesse ponto, medida pelo jogo (16,0 m acima do elipsoide).
	 * Com ela, a origem do mundo fica no chão, e o foguete não começa enterrado.
	 */
	inline Vehicle::FLaunchSite MakeAlcantara()
	{
		return {.Name = "Alcântara", .Latitude = Orbital::DegToRad(-2.31770), .Longitude = Orbital::DegToRad(-44.36779), .Height = 16.0};
	}

	inline Vehicle::FLaunchSite MakeCapeCanaveral()
	{
		return {.Name = "Cabo Canaveral", .Latitude = Orbital::DegToRad(28.5623), .Longitude = Orbital::DegToRad(-80.5774)};
	}
}
