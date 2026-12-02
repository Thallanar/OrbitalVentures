#include "LaunchPadActor.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Flight/FlightSimulationSubsystem.h"

namespace
{
	const TCHAR* const LaunchPadMeshPath = TEXT("/Game/Sites/LaunchPad/SM_LaunchPad.SM_LaunchPad");
	const TCHAR* const LaunchPadArmPath = TEXT("/Game/Sites/LaunchPad/SM_LaunchPad_Arm.SM_LaunchPad_Arm");

	// O pátio, do contrato de modelagem: x de −40 a 50 m e y de −35 a 35 m.
	const FBox2D LaunchPadDeck(FVector2D(-40.0, -35.0), FVector2D(50.0, 35.0));

	// Quanto o braço gira para sair do caminho. A 90°, ele ficaria rente à face leste da torre; 70° deixa folga.
	constexpr double ArmRetractDegrees = 70.0;

	struct FArmSchedule
	{
		const TCHAR* Socket;
		double RetractStart; // s antes do lançamento
		double RetractEnd;
	};
	// Primeiro o braço da carenagem, depois o do 2º estágio, que fica até perto do fim, como nos lançadores reais.
	constexpr FArmSchedule ArmSchedules[] = {
		{TEXT("Arm_Fairing"), 10.0, 6.0},
		{TEXT("Arm_S2"), 6.0, 2.0},
	};
}

ALaunchPadActor::ALaunchPadActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Pad = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Pad"));
	// Móvel só porque a malha entra depois da criação do ator; a plataforma não se mexe.
	Pad->SetMobility(EComponentMobility::Movable);
	Pad->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RootComponent = Pad;
}

bool ALaunchPadActor::Build()
{
	UStaticMesh* PadMesh = LoadObject<UStaticMesh>(nullptr, LaunchPadMeshPath);
	if (!PadMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: o foguete fica sem plataforma."), LaunchPadMeshPath);
		return false;
	}
	Pad->SetStaticMesh(PadMesh);

	UStaticMesh* ArmMesh = LoadObject<UStaticMesh>(nullptr, LaunchPadArmPath);
	if (!ArmMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: a plataforma fica sem bracos."), LaunchPadArmPath);
		return true;
	}
	for (const FArmSchedule& Schedule : ArmSchedules)
	{
		if (!Pad->DoesSocketExist(Schedule.Socket))
		{
			UE_LOG(LogFlight, Warning, TEXT("Socket %s nao existe em SM_LaunchPad: braco de fora."), Schedule.Socket);
			continue;
		}
		UStaticMeshComponent* Arm = NewObject<UStaticMeshComponent>(this);
		Arm->SetMobility(EComponentMobility::Movable);
		Arm->SetupAttachment(Pad, Schedule.Socket);
		Arm->SetStaticMesh(ArmMesh);
		Arm->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Arm->RegisterComponent();
		AddInstanceComponent(Arm);
		ArmComponents.Add(Arm);
		Arms.Add({Arm, Schedule.RetractStart, Schedule.RetractEnd});
	}
	return true;
}

void ALaunchPadActor::SetSecondsToLaunch(double SecondsToLaunch)
{
	for (const FArm& Arm : Arms)
	{
		const double Progress = FMath::Clamp((Arm.RetractStart - SecondsToLaunch) / (Arm.RetractStart - Arm.RetractEnd), 0.0, 1.0);
		const double Smooth = Progress * Progress * (3.0 - 2.0 * Progress);
		// Yaw negativo leva o +X do braço para o −Y do socket, o lado sem a torre.
		Arm.Component->SetRelativeRotation(FRotator(0.0, -ArmRetractDegrees * Smooth, 0.0));
	}
}

FBox2D ALaunchPadActor::GetDeckRectangle()
{
	return LaunchPadDeck;
}
