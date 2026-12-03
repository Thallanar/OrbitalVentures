#pragma once

#include <string>

#include "Orbital/Constants.h"
#include "Orbital/Vec3.h"
#include "Vehicle/VehicleSimApi.h"

namespace Vehicle
{
	/** Coordenadas geodésicas sobre o elipsoide WGS84: latitude e longitude em radianos, altura em metros. */
	struct FLaunchSite
	{
		std::string Name;
		double Latitude = 0.0;
		double Longitude = 0.0;
		double Height = 0.0;
	};

	/** Os ajustes que o jogador faz antes do voo. */
	struct FAscentProfile
	{
		double TargetAltitude = 200e3;     // m, órbita circular alvo
		double TargetInclination = 0.0;    // rad; abaixo da latitude do sítio vira lançamento para leste
		// O padrão foi afinado com o LaunchSim para o Kestrel 9 com 10 t: logo acima da torre, a guiagem tomba o
		// foguete a 0,75°/s, como nos lançadores reais, e o giro gravitacional assume na mesma taxa quando a direção
		// do movimento alcança o nariz. O 2º estágio corrige só uns 1° na ignição, e o voo ainda chega à órbita
		// perdendo um motor na decolagem.
		double PitchoverAltitude = 200.0;                       // m, onde começa o giro
		double Aggressiveness = 0.6;                            // 0..1: até quanto o foguete inclina no tombo
		double PitchoverRate = 0.75 * Orbital::Constants::Pi / 180.0; // rad/s com que a guiagem pede o tombo; 0 = de uma vez
		double MaxAcceleration = 4.0 * Orbital::Constants::StandardGravity; // m/s²; <= 0 desliga o limite
	};

	struct FLaunchPlane
	{
		Orbital::FVec3 Normal;           // normal do plano orbital alvo, no referencial inercial
		double Inclination = 0.0;        // rad, a inclinação que o plano realmente tem
		bool bInclinationReachable = true;
	};

	/**
	 * Plano orbital alvo a partir da posição inercial do sítio. Inclinações abaixo da latitude não são
	 * alcançáveis sem manobra de plano: o plano cai para o lançamento a leste e o resultado avisa.
	 */
	VEHICLESIM_API FLaunchPlane ComputeLaunchPlane(const Orbital::FVec3& SitePosition, double TargetInclination);

	/** Ângulo (rad) do chute inicial do giro gravitacional para uma agressividade 0..1. */
	VEHICLESIM_API double PitchoverKickAngle(double Aggressiveness);

	/**
	 * A direção que o veículo consegue apontar a partir de Current, girando no máximo MaxAngle (rad) em direção a
	 * Target. Os dois vetores são unitários. Com MaxAngle <= 0, não há limite e o resultado é Target.
	 */
	VEHICLESIM_API Orbital::FVec3 SlewToward(const Orbital::FVec3& Current, const Orbital::FVec3& Target, double MaxAngle);

	/** A atitude de um veículo que gira com inércia: para onde o eixo aponta e a velocidade angular dele. */
	struct FAttitudeState
	{
		Orbital::FVec3 Direction;       // unitária, para onde aponta o nariz
		Orbital::FVec3 AngularVelocity; // rad/s, perpendicular a Direction (o rolamento não entra)
	};

	/**
	 * Um passo de Dt da atitude em direção a Target. O controle acelera o giro aos poucos (MaxAcceleration, em
	 * rad/s²), não passa de MaxRate (rad/s) e freia a tempo de parar no alvo, sem passar dele, como um veículo com
	 * inércia. Com MaxRate <= 0, aponta para Target de uma vez; com MaxAcceleration <= 0, só a velocidade é limitada.
	 */
	VEHICLESIM_API FAttitudeState StepAttitude(const FAttitudeState& State, const Orbital::FVec3& Target, double MaxRate,
		double MaxAcceleration, double Dt);

	/** A orientação de um satélite apontado para a Terra (nadir), no mesmo referencial do estado de entrada. */
	struct FNadirFrame
	{
		Orbital::FVec3 Down;       // unitário, para o centro da Terra: para onde o telescópio aponta
		Orbital::FVec3 AlongTrack; // unitário, perpendicular a Down, no sentido do movimento
	};

	/** O satélite de observação com o telescópio para a Terra e a frente na direção em que ele anda. */
	VEHICLESIM_API FNadirFrame NadirPointing(const Orbital::FVec3& Position, const Orbital::FVec3& Velocity);

	struct FClosedLoopInput
	{
		Orbital::FStateVector State;
		Orbital::FVec3 PlaneNormal;
		double TargetRadius = 0.0;       // m
		double Mu = 0.0;                 // m³/s²
		double ThrustAcceleration = 0.0; // m/s², com o estrangulamento atual
		double ExhaustVelocity = 0.0;    // m/s
	};

	struct FClosedLoopCommand
	{
		Orbital::FVec3 Direction; // unitário, inercial
		double TimeToGo = 0.0;    // s, estimativa até o corte
	};

	/**
	 * Guiagem em malha fechada da fase superior: recalcula a cada passo a aceleração vertical e lateral
	 * que leva o veículo à altitude alvo com velocidade vertical nula e ao plano alvo, com a velocidade
	 * horizontal crescendo até a circular. Perder empuxo muda a estimativa de tempo e a direção se
	 * ajusta sozinha — é isso que permite contornar a perda de um motor.
	 */
	VEHICLESIM_API FClosedLoopCommand ComputeClosedLoopCommand(const FClosedLoopInput& Input);
}
