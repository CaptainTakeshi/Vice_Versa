#pragma once

#include "CoreMinimal.h"

class APlayerController;
class UCameraComponent;
class UUserWidget;

namespace VVOptions
{
	void Start(AActor* Actor, UCameraComponent* Camera);
	void End(AActor* Actor);
	void Show(APlayerController* PC, UUserWidget* PauseMenu);
	bool Dismiss();
	int32 RunningAPI();
	bool HasExplicitAPI();
	bool RelaunchWithAPI(int32 API);
	float LookScale(bool bPitch);
	void StickLook(APlayerController* PC, float DeltaSeconds);
	bool PauseBlur();
}
