#pragma once

#include "Orbital/Geodesy.h"
#include "Orbital/OrbitalCoreApi.h"
#include "Orbital/Vec3.h"

// Referenciais de coordenadas da Terra.
//
// Inercial: Z no eixo de rotação e, no instante zero, alinhado ao referencial fixo na Terra. É o referencial
// da simulação de voo.
// Fixo na Terra: gira com ela; X no meridiano de longitude zero. É o referencial das coordenadas geodésicas.
// Local: leste, norte e cima (a normal ao elipsoide) a partir de um ponto de origem, como a plataforma.
namespace Orbital
{
	ORBITALCORE_API FVec3 InertialToEarthFixed(const FVec3& Inertial, double Time);
	ORBITALCORE_API FVec3 EarthFixedToInertial(const FVec3& EarthFixed, double Time);

	/** Converte posição e velocidade: a velocidade fixa na Terra desconta o arrasto da rotação (ω × r). */
	ORBITALCORE_API FStateVector InertialStateToEarthFixed(const FStateVector& Inertial, double Time);

	struct FLocalFrame
	{
		FVec3 Origin; // fixo na Terra
		FVec3 East;
		FVec3 North;
		FVec3 Up;
	};

	ORBITALCORE_API FLocalFrame MakeLocalFrame(const FGeodeticCoordinates& Origin);

	/** Coordenadas locais (leste, norte, cima) em metros de uma posição fixa na Terra. */
	ORBITALCORE_API FVec3 EarthFixedToLocal(const FLocalFrame& Frame, const FVec3& EarthFixed);
	ORBITALCORE_API FVec3 LocalToEarthFixed(const FLocalFrame& Frame, const FVec3& Local);

	/** Direções não têm origem: só a rotação é aplicada. */
	ORBITALCORE_API FVec3 EarthFixedDirectionToLocal(const FLocalFrame& Frame, const FVec3& Direction);
}
