#include "OrbitMapActor.h"

#include "Components/LineBatchComponent.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "Orbital/Constants.h"
#include "Orbital/OrbitalElements.h"

namespace
{
	constexpr int32 MapOrbitPoints = 256;
	constexpr double MapMaxRadiusInEarthRadii = 20.0; // até onde uma trajetória aberta é desenhada
	constexpr float MapHiddenOpacity = 0.35f;          // a parte da órbita atrás do planeta

	// Cores da paleta categórica de referência (docs/img): o veículo em azul e, depois da soltura, o satélite em
	// azul e o estágio em cinza, que sai de cena.
	const FLinearColor VehicleColor = FLinearColor::FromSRGBColor(FColor(0x25, 0x7d, 0xe0));
	const FLinearColor SpentStageColor = FLinearColor::FromSRGBColor(FColor(0x9c, 0x9c, 0x9c));
}

AOrbitMapActor::AOrbitMapActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Lines = CreateDefaultSubobject<ULineBatchComponent>(TEXT("Lines"));
	RootComponent = Lines;
}

void AOrbitMapActor::Draw(const UFlightSimulationSubsystem& Flight, int32 PayloadBody, double LineThickness, double MarkerSize)
{
	Lines->Flush();
	const Vehicle::FLaunchSimulation* Simulation = Flight.GetSimulation();
	if (!Simulation)
	{
		return;
	}
	const double Time = Simulation->GetTime();
	const double Mu = Orbital::Constants::Earth::Mu;
	const double MaxRadius = MapMaxRadiusInEarthRadii * Orbital::Constants::Earth::EquatorialRadius;
	const double SurfaceRadius = Orbital::Constants::Earth::EquatorialRadius * (1.0 - Orbital::Constants::Earth::Flattening);

	// Cada órbita vai duas vezes: uma por cima de tudo, apagada, que mostra a parte atrás do planeta, e outra na
	// cena, que a Terra esconde. Na frente do planeta, a segunda cobre a primeira e a linha aparece inteira.
	auto DrawOrbit = [&](const Orbital::FStateVector& State, const FLinearColor& Color)
	{
		const std::vector<Orbital::FVec3> Path = Orbital::SampleOrbitPath(State, Mu, MapOrbitPoints, MaxRadius);
		const FLinearColor Hidden(Color.R, Color.G, Color.B, MapHiddenOpacity);
		for (size_t Index = 1; Index < Path.size(); ++Index)
		{
			// Só o que existe de verdade: numa trajetória que ainda não é órbita, a parte da elipse por dentro da Terra
			// é onde o foguete estaria se o planeta fosse um ponto. No mapa, ela fica de fora.
			if (Orbital::Length(Path[Index - 1]) < SurfaceRadius && Orbital::Length(Path[Index]) < SurfaceRadius)
			{
				continue;
			}
			const FVector Start = Flight.InertialToWorld(Path[Index - 1], Time);
			const FVector End = Flight.InertialToWorld(Path[Index], Time);
			Lines->DrawLine(Start, End, Hidden, SDPG_Foreground, static_cast<float>(0.6 * LineThickness));
			Lines->DrawLine(Start, End, Color, SDPG_World, static_cast<float>(LineThickness));
		}
		const FVector Body = Flight.InertialToWorld(State.Position, Time);
		Lines->DrawPoint(Body, Hidden, static_cast<float>(MarkerSize), SDPG_Foreground);
		Lines->DrawPoint(Body, Color, static_cast<float>(MarkerSize), SDPG_World);
	};

	Orbital::FStateVector Payload;
	const bool bPayloadFree = PayloadBody != INDEX_NONE && Flight.GetLooseBodyInertialState(PayloadBody, Payload);
	DrawOrbit(Simulation->GetState(), bPayloadFree ? SpentStageColor : VehicleColor);
	if (bPayloadFree)
	{
		DrawOrbit(Payload, VehicleColor);
	}
}

void AOrbitMapActor::Clear()
{
	Lines->Flush();
}
