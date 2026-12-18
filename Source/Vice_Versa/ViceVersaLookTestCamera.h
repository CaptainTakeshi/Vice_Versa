#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "ViceVersaLookTestCamera.generated.h"

class UCameraComponent;
class USceneComponent;

/**
 * Fixed camera pawn for the Step 1 look test only. It auto-possesses the first
 * player so Play mode shows the scene without the project's test pawn.
 * Step 4 replaces this with the real third-person character camera.
 */
UCLASS()
class VICE_VERSA_API AViceVersaLookTestCamera : public APawn
{
	GENERATED_BODY()

public:
	AViceVersaLookTestCamera();

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UCameraComponent> Camera;
};
