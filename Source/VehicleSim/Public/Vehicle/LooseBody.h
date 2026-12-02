#pragma once

#include "Orbital/Vec3.h"
#include "Vehicle/VehicleSimApi.h"

namespace Vehicle
{
	/**
	 * Uma peça solta do veículo, como um estágio separado ou uma metade da carenagem: segue só a gravidade da
	 * Terra (ponto de massa mais J2), no referencial inercial, em passos fixos.
	 *
	 * Não tem arrasto. As peças se soltam acima de 70 km, onde o ar é rarefeito, e o jogo só as acompanha
	 * enquanto estão perto do foguete. Avançar em pedaços de qualquer tamanho dá o mesmo resultado, como no voo.
	 */
	class VEHICLESIM_API FLooseBody
	{
	public:
		static constexpr double FixedTimeStep = 0.1; // s

		FLooseBody(const Orbital::FStateVector& InertialState, double StartTime);

		/** Avança até o instante pedido; instantes no passado não fazem nada. */
		void AdvanceTo(double Time);

		const Orbital::FStateVector& GetState() const { return State; }
		double GetTime() const { return CurrentTime; }

	private:
		Orbital::FStateVector GridState; // no último múltiplo de FixedTimeStep desde a soltura
		double GridTime = 0.0;
		Orbital::FStateVector State;
		double CurrentTime = 0.0;
	};
}
