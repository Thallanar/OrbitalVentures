#include <algorithm>
#include <cmath>

#include "TestHarness.h"

#include "Orbital/Constants.h"
#include "Orbital/MathUtil.h"
#include "Vehicle/ReferenceVehicles.h"
#include "Vehicle/Aerodynamics.h"
#include "Vehicle/Guidance.h"
#include "Vehicle/VehicleDef.h"

using namespace Vehicle;

namespace
{
	Orbital::FVec3 SurfacePosition(double LatitudeDegrees, double LongitudeDegrees)
	{
		const double Lat = Orbital::DegToRad(LatitudeDegrees);
		const double Lon = Orbital::DegToRad(LongitudeDegrees);
		const double Re = Orbital::Constants::Earth::EquatorialRadius;
		return {Re * std::cos(Lat) * std::cos(Lon), Re * std::cos(Lat) * std::sin(Lon), Re * std::sin(Lat)};
	}
}

OV_TEST(EngineThrustVariesWithPressure)
{
	const FEngineDef Engine = ReferenceVehicles::MakeBoosterEngine();
	const double G0 = Orbital::Constants::StandardGravity;
	const double Flow = MassFlowRate(Engine);

	OV_CHECK_NEAR(Flow, Engine.VacuumThrust / (Engine.VacuumIsp * G0), 1e-9);
	OV_CHECK_NEAR(ThrustAtPressure(Engine, 0.0), Engine.VacuumThrust, 1e-6);
	OV_CHECK_NEAR(ThrustAtPressure(Engine, 101325.0), Flow * Engine.SeaLevelIsp * G0, 1e-6);
	OV_CHECK(ThrustAtPressure(Engine, 50000.0) < Engine.VacuumThrust);
	OV_CHECK(ThrustAtPressure(Engine, 50000.0) > ThrustAtPressure(Engine, 101325.0));
}

OV_TEST(DragCoefficientPeaksTransonic)
{
	OV_CHECK(DragCoefficient(1.1) > DragCoefficient(0.5));
	OV_CHECK(DragCoefficient(1.1) > DragCoefficient(2.0));
	OV_CHECK(DragCoefficient(2.0) > DragCoefficient(5.0));
	OV_CHECK_NEAR(DragCoefficient(-1.0), DragCoefficient(0.0), 1e-12);
	OV_CHECK_NEAR(DragCoefficient(50.0), DragCoefficient(10.0), 1e-12);
}

OV_TEST(LaunchPlaneInclinations)
{
	const double CapeLatitude = 28.5623;
	const Orbital::FVec3 Cape = SurfacePosition(CapeLatitude, -80.5774);

	const FLaunchPlane DueEast = ComputeLaunchPlane(Cape, Orbital::DegToRad(CapeLatitude));
	OV_CHECK(DueEast.bInclinationReachable);
	OV_CHECK_NEAR(Orbital::RadToDeg(DueEast.Inclination), CapeLatitude, 1e-6);

	const FLaunchPlane Iss = ComputeLaunchPlane(Cape, Orbital::DegToRad(51.6));
	OV_CHECK(Iss.bInclinationReachable);
	OV_CHECK_NEAR(Orbital::RadToDeg(Iss.Inclination), 51.6, 1e-6);

	const FLaunchPlane SunSynchronous = ComputeLaunchPlane(Cape, Orbital::DegToRad(98.2));
	OV_CHECK(SunSynchronous.bInclinationReachable);
	OV_CHECK_NEAR(Orbital::RadToDeg(SunSynchronous.Inclination), 98.2, 1e-6);

	// Abaixo da latitude do sítio não há azimute que chegue lá: o plano cai para o lançamento a leste.
	const FLaunchPlane TooLow = ComputeLaunchPlane(Cape, Orbital::DegToRad(10.0));
	OV_CHECK(!TooLow.bInclinationReachable);
	OV_CHECK_NEAR(Orbital::RadToDeg(TooLow.Inclination), CapeLatitude, 1e-6);
}

OV_TEST(PitchoverKickIsClampedToItsRange)
{
	OV_CHECK_NEAR(PitchoverKickAngle(-1.0), PitchoverKickAngle(0.0), 1e-12);
	OV_CHECK_NEAR(PitchoverKickAngle(2.0), PitchoverKickAngle(1.0), 1e-12);
	OV_CHECK(PitchoverKickAngle(0.0) < PitchoverKickAngle(0.5));
	OV_CHECK(PitchoverKickAngle(0.5) < PitchoverKickAngle(1.0));
}

OV_TEST(RollProgramStartsAboveTowerAndEndsEarlyInTheTurn)
{
	const FRollProgram Program;
	// Na mesa e até passar a torre, nada de rolamento; depois, completo no começo do giro gravitacional.
	OV_CHECK_NEAR(RollProgramFraction(0.0, Program), 0.0, 1e-12);
	OV_CHECK_NEAR(RollProgramFraction(Program.StartHeight, Program), 0.0, 1e-12);
	OV_CHECK(Program.StartHeight > 82.0);
	OV_CHECK_NEAR(RollProgramFraction(Program.EndHeight, Program), 1.0, 1e-12);
	OV_CHECK(Program.EndHeight > FAscentProfile().PitchoverAltitude && Program.EndHeight <= 1500.0);
	OV_CHECK_NEAR(RollProgramFraction(1e6, Program), 1.0, 1e-12);

	// Sobe sem voltar atrás e passa pela metade no meio do trecho.
	double Previous = 0.0;
	for (double Height = 0.0; Height <= 1000.0; Height += 10.0)
	{
		const double Fraction = RollProgramFraction(Height, Program);
		OV_CHECK(Fraction >= Previous);
		Previous = Fraction;
	}
	OV_CHECK_NEAR(RollProgramFraction(0.5 * (Program.StartHeight + Program.EndHeight), Program), 0.5, 1e-12);
}

OV_TEST(SlewTowardLimitsTheTurnPerStep)
{
	const Orbital::FVec3 Up(0.0, 0.0, 1.0);
	const Orbital::FVec3 East(1.0, 0.0, 0.0);
	const double Step = Orbital::DegToRad(0.5);

	// Longe do alvo, gira exatamente o limite, no plano dos dois vetores, e continua unitário.
	const Orbital::FVec3 First = SlewToward(Up, East, Step);
	OV_CHECK_NEAR(std::acos(Orbital::Dot(Up, First)), Step, 1e-12);
	OV_CHECK_NEAR(First.Y, 0.0, 1e-12);
	OV_CHECK(First.X > 0.0);
	OV_CHECK_NEAR(Orbital::Length(First), 1.0, 1e-12);

	// Perto do alvo, chega nele; sem limite, chega de uma vez.
	const Orbital::FVec3 Near = Orbital::Normalized(Up * std::cos(Orbital::DegToRad(0.2)) + East * std::sin(Orbital::DegToRad(0.2)));
	const Orbital::FVec3 Arrived = SlewToward(Up, Near, Step);
	OV_CHECK(Arrived.X == Near.X && Arrived.Y == Near.Y && Arrived.Z == Near.Z);
	const Orbital::FVec3 Unlimited = SlewToward(Up, East, 0.0);
	OV_CHECK(Unlimited.X == East.X && Unlimited.Z == East.Z);

	// 90° a 0,5° por passo levam 180 passos.
	Orbital::FVec3 Current = Up;
	int Steps = 0;
	while (Orbital::Dot(Current, East) < 1.0 - 1e-12 && Steps < 1000)
	{
		Current = SlewToward(Current, East, Step);
		++Steps;
	}
	OV_CHECK(Steps == 180);

	// Vetores opostos não definem um plano, mas o giro continua limitado e unitário.
	const Orbital::FVec3 Flipped = SlewToward(Up, -Up, Step);
	OV_CHECK_NEAR(std::acos(Orbital::Dot(Up, Flipped)), Step, 1e-9);
	OV_CHECK_NEAR(Orbital::Length(Flipped), 1.0, 1e-12);
}

OV_TEST(AttitudeTurnsWithInertiaAndStopsOnTarget)
{
	const Orbital::FVec3 Up(0.0, 0.0, 1.0);
	const double Tilt = Orbital::DegToRad(10.0);
	const Orbital::FVec3 Target(std::sin(Tilt), 0.0, std::cos(Tilt));
	const double MaxRate = Orbital::DegToRad(2.0);
	const double MaxAcceleration = Orbital::DegToRad(0.5);
	const double Dt = 0.05;

	// Parte do repouso, acelera aos poucos, não passa do limite e para no alvo sem passar dele.
	FAttitudeState State{Up, Orbital::FVec3(0.0, 0.0, 0.0)};
	double PreviousRate = 0.0;
	double PeakRate = 0.0;
	double PreviousError = std::acos(Orbital::Dot(Up, Target));
	double Time = 0.0;
	bool bRateJumped = false;
	bool bOvershot = false;
	while (Time < 30.0)
	{
		State = StepAttitude(State, Target, MaxRate, MaxAcceleration, Dt);
		Time += Dt;
		const double Rate = Orbital::Length(State.AngularVelocity);
		bRateJumped = bRateJumped || std::abs(Rate - PreviousRate) > MaxAcceleration * Dt * (1.0 + 1e-9);
		PeakRate = std::max(PeakRate, Rate);
		const double Error = std::acos(std::clamp(Orbital::Dot(State.Direction, Target), -1.0, 1.0));
		bOvershot = bOvershot || Error > PreviousError + 1e-9;
		PreviousRate = Rate;
		PreviousError = Error;
		OV_CHECK_NEAR(Orbital::Length(State.Direction), 1.0, 1e-12);
	}
	OV_CHECK(!bRateJumped);
	OV_CHECK(!bOvershot);
	OV_CHECK(PeakRate <= MaxRate * (1.0 + 1e-9));
	OV_CHECK(PeakRate > 0.9 * MaxRate);
	OV_CHECK(PreviousError < Orbital::DegToRad(0.01));
	OV_CHECK(Orbital::Length(State.AngularVelocity) < Orbital::DegToRad(0.05));

	// 10° com 2°/s e 0,5°/s²: 4 s acelerando, 1 s a 2°/s e 4 s freando, uns 9 s no total.
	FAttitudeState Timed{Up, Orbital::FVec3(0.0, 0.0, 0.0)};
	double Elapsed = 0.0;
	while (std::acos(std::clamp(Orbital::Dot(Timed.Direction, Target), -1.0, 1.0)) > Orbital::DegToRad(0.1) && Elapsed < 30.0)
	{
		Timed = StepAttitude(Timed, Target, MaxRate, MaxAcceleration, Dt);
		Elapsed += Dt;
	}
	OV_CHECK(Elapsed > 7.5 && Elapsed < 10.0);
}
