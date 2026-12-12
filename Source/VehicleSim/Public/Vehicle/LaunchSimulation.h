#pragma once

#include "Weather/Weather.h"
#include <cstdint>
#include <vector>

#include "Orbital/Vec3.h"
#include "Vehicle/Guidance.h"
#include "Vehicle/VehicleDef.h"
#include "Vehicle/VehicleSimApi.h"

namespace Vehicle
{
	enum class EFlightPhase : uint8_t
	{
		VerticalAscent,
		Pitchover,
		GravityTurn,
		StagingCoast,
		ClosedLoop,
		Orbit,    // depois da inserção: o estágio e a carga seguem em órbita, sem empuxo
		Finished,
	};

	enum class EFlightEventType : uint8_t
	{
		Liftoff,
		PitchoverStart,
		MaxQ,
		FairingJettison,
		StageCutoff,
		StageSeparation,
		StageIgnition,
		EngineFailure,
		StructuralFailure,
		OrbitInsertion,
		PayloadSeparation,
		Impact,
	};

	enum class EFlightOutcome : uint8_t
	{
		InFlight,
		OrbitAchieved,
		SuborbitalCutoff,    // cortou com a energia alvo, mas o perigeu ficou dentro da atmosfera
		PropellantExhausted, // o último estágio acabou antes da órbita
		StructuralFailure,   // pressão dinâmica acima do limite da estrutura
		Impact,
	};

	struct FFlightEvent
	{
		double Time = 0.0;
		EFlightEventType Type = EFlightEventType::Liftoff;
		int StageIndex = 0;
		double Value = 0.0; // MaxQ e StructuralFailure: pressão dinâmica (Pa); EngineFailure: motores perdidos
	};

	/** Uma falha agendada: a partir de Time, o estágio perde EnginesLost motores. */
	struct FEngineFailure
	{
		double Time = 0.0;
		int StageIndex = 0;
		int EnginesLost = 1;
	};

	struct FTelemetry
	{
		double Time = 0.0;
		EFlightPhase Phase = EFlightPhase::VerticalAscent;
		int StageIndex = 0;
		int ActiveEngines = 0;
		double Altitude = 0.0;           // m acima do elipsoide WGS84
		double InertialSpeed = 0.0;      // m/s
		double Airspeed = 0.0;           // m/s, relativa à atmosfera que gira com a Terra
		double Mach = 0.0;
		double DynamicPressure = 0.0;    // Pa
		double ThrustAcceleration = 0.0; // m/s²
		double Throttle = 0.0;           // 0..1
		double PitchAngle = 0.0;         // rad acima do horizonte local (plano tangente ao elipsoide)
		double Mass = 0.0;               // kg
		double DeltaVRemaining = 0.0;    // m/s, no vácuo
		double ApoapsisAltitude = 0.0;   // m acima do raio equatorial, a convenção usual para órbitas
		double PeriapsisAltitude = 0.0;  // m acima do raio equatorial
		double Inclination = 0.0;        // rad
		Orbital::FVec3 ThrustDirection;  // inercial e unitária; guarda a última direção quando o motor está desligado
		bool bFairingAttached = false;
		bool bPayloadAttached = false;
	};

	/** Nomes estáveis, sem acento, para logs e comparação entre o LaunchSim e a Unreal. */
	VEHICLESIM_API const char* FlightPhaseName(EFlightPhase Phase);
	VEHICLESIM_API const char* FlightEventName(EFlightEventType Type);
	VEHICLESIM_API const char* FlightOutcomeName(EFlightOutcome Outcome);

	/**
	 * Voo de um lançador da plataforma até o corte, em passos fixos. Acelerar o tempo só executa mais
	 * passos por quadro: o resultado é o mesmo em qualquer velocidade de tempo.
	 */
	class VEHICLESIM_API FLaunchSimulation
	{
	public:
		static constexpr double FixedTimeStep = 0.05; // s

		FLaunchSimulation(FVehicleDef InDefinition, FLaunchSite InSite, FAscentProfile InProfile);

		void ScheduleEngineFailure(const FEngineFailure& Failure);

		/** O vento do dia, por altitude (Weather::FWindProfile). Sem chamar, o ar só gira com a Terra. */
		void SetWind(const Weather::FWindProfile& InWind) { Wind = InWind; }
		const Weather::FWindProfile& GetWind() const { return Wind; }

		/**
		 * Avança um intervalo de tempo real (já multiplicado pelo time warp). Retorna os passos executados. Para no
		 * passo em que o voo termina, guardando o resto do intervalo para a próxima chamada.
		 */
		int Advance(double DeltaSeconds);
		void Step();
		/** Avança até o fim do voo (IsFlightOver) ou até MaxDuration. */
		void RunToCompletion(double MaxDuration = 3600.0);

		/**
		 * O voo acabou: falhou, ou chegou à órbita e já soltou a carga. Entre a inserção e a soltura o resultado já
		 * é OrbitAchieved, mas a missão continua. Em órbita, Step continua avançando o estágio mesmo depois do fim.
		 */
		bool IsFlightOver() const;

		const FVehicleDef& GetDefinition() const { return Definition; }
		const FLaunchSite& GetSite() const { return Site; }
		const FAscentProfile& GetProfile() const { return Profile; }
		EFlightOutcome GetOutcome() const { return Outcome; }
		EFlightPhase GetPhase() const { return Phase; }
		double GetTime() const { return Time; }
		int64_t GetStepCount() const { return StepCount; }
		const Orbital::FStateVector& GetState() const { return State; }
		const FLaunchPlane& GetLaunchPlane() const { return Plane; }
		const std::vector<FFlightEvent>& GetEvents() const { return Events; }
		/** Para onde o nariz aponta, no referencial inercial: a mesma ThrustDirection da telemetria, sem calcular o resto. */
		const Orbital::FVec3& GetAttitude() const { return LastDirection; }
		FTelemetry GetTelemetry() const;

	private:
		double CurrentMass() const;
		double ReferenceArea() const;
		double DeltaVRemaining() const;
		double AirFlightPathAngle() const;
		Orbital::FVec3 LaunchHeadingDirection() const;
		Orbital::FVec3 ComputeThrustDirection(double ThrustAcceleration);
		void ApplyDueEngineFailures();
		void UpdateFlightState();
		void HandleStageBurnout();
		void CutOffAtTargetEnergy();
		void AddEvent(EFlightEventType Type, int EventStage, double Value = 0.0);

		FVehicleDef Definition;
		FLaunchSite Site;
		FAscentProfile Profile;
		FLaunchPlane Plane;
		double KickAngle = 0.0;
		double PitchoverStartTime = 0.0; // s, quando o tombo começou
		double TargetRadius = 0.0;
		double LaunchHeading = 0.0; // rad a partir do norte, na Terra que gira

		Weather::FWindProfile Wind;
		Orbital::FStateVector State;
		double Time = 0.0;
		int64_t StepCount = 0;
		double Accumulator = 0.0;

		EFlightPhase Phase = EFlightPhase::VerticalAscent;
		EFlightOutcome Outcome = EFlightOutcome::InFlight;
		int StageIndex = 0;
		std::vector<double> StagePropellant;
		std::vector<int> StageEngines;
		bool bFairingAttached = false;
		bool bPayloadAttached = false;
		double InsertionTime = 0.0;
		bool bLiftedOff = false;
		bool bClosedLoopEngaged = false;
		double StagingTimer = 0.0;
		bool bSeparationPending = false; // o estágio cortou, mas ainda não se separou

		Orbital::FVec3 LastDirection;
		Orbital::FVec3 AttitudeRate; // rad/s, a velocidade angular do eixo do veículo
		double LastThrottle = 0.0;
		double LastThrustAcceleration = 0.0;

		double PeakDynamicPressure = 0.0;
		double PeakDynamicPressureTime = 0.0;
		bool bMaxQReported = false;

		std::vector<FEngineFailure> PendingFailures;
		std::vector<FFlightEvent> Events;
	};
}
