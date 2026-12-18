#include "ViceVersaLookTestCamera.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"

AViceVersaLookTestCamera::AViceVersaLookTestCamera()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Root);
	Camera->SetFieldOfView(75.0f);

	// Retired from Play; the player character owns the view now. Keep the class
	// out of the possession path so a stray placement cannot steal the camera.
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
}
