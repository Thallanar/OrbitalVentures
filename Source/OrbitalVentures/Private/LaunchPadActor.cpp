#include "LaunchPadActor.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Flight/FlightSimulationSubsystem.h"

namespace
{
	const TCHAR* const LaunchPadMeshPath = TEXT("/Game/Sites/LaunchPad/SM_LaunchPad.SM_LaunchPad");
	const TCHAR* const LaunchPadArmPath = TEXT("/Game/Sites/LaunchPad/SM_LaunchPad_Arm.SM_LaunchPad_Arm");

	// O pátio, do contrato de modelagem, nos eixos da plataforma: x de −40 a 50 m e y de −35 a 35 m.
	const FBox2D LaunchPadDeck(FVector2D(-40.0, -35.0), FVector2D(50.0, 35.0));

	// A plataforma vai girada 90° no mundo: o +X dela, para onde a vala leva o jato, aponta para o sul, e a torre
	// fica ao norte. Assim o foguete sai da mesa já com a frente (+X) para o sul, a orientação do voo, e não precisa
	// rolar em torno do eixo depois da torre, como o Falcon 9, cuja plataforma já é alinhada com o voo.
	constexpr double LaunchPadYawDegrees = 90.0;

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

bool ALaunchPadActor::GetSocketLocation(FName Socket, FVector& OutLocation) const
{
	if (!Pad || !Pad->GetStaticMesh() || !Pad->DoesSocketExist(Socket))
	{
		return false;
	}
	OutLocation = Pad->GetSocketLocation(Socket);
	return true;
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

FRotator ALaunchPadActor::GetPlacementRotation()
{
	return FRotator(0.0, LaunchPadYawDegrees, 0.0);
}

FBox2D ALaunchPadActor::GetDeckRectangle()
{
	// Os cantos do pátio, girados com a plataforma para os eixos do mundo.
	const FRotator Placement = GetPlacementRotation();
	FBox2D World(ForceInit);
	for (const FVector2D& Corner : {LaunchPadDeck.Min, FVector2D(LaunchPadDeck.Max.X, LaunchPadDeck.Min.Y), LaunchPadDeck.Max,
		FVector2D(LaunchPadDeck.Min.X, LaunchPadDeck.Max.Y)})
	{
		const FVector Rotated = Placement.RotateVector(FVector(Corner, 0.0));
		World += FVector2D(Rotated.X, Rotated.Y);
	}
	return World;
}
