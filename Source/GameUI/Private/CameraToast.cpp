#include "CameraToast.h"

#include "ConsoleStyle.h"

using namespace ConsoleStyle;

void SCameraToast::Construct(const FArguments& InArgs)
{
	SetVisibility(EVisibility::HitTestInvisible);
	auto Opacity = [this]
	{
		// Inteiro durante ShowSeconds, depois some em FadeSeconds.
		return FMath::Clamp(1.0f - (Age - ShowSeconds) / FadeSeconds, 0.0f, 1.0f);
	};

	ChildSlot
	.HAlign(HAlign_Center)
	.VAlign(VAlign_Top)
	.Padding(0.0f, 64.0f, 0.0f, 0.0f) // logo abaixo da barra de missão dos consoles
	[
		SNew(SBorder)
		.BorderImage(SolidBrush())
		.BorderBackgroundColor_Lambda([Opacity] { return FSlateColor(ConsoleHeaderBackground.CopyWithNewOpacity(ConsoleHeaderBackground.A * Opacity())); })
		.ColorAndOpacity_Lambda([Opacity] { return FLinearColor(1.0f, 1.0f, 1.0f, Opacity()); })
		.Visibility_Lambda([Opacity] { return Opacity() > 0.0f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		.Padding(FMargin(18.0f, 8.0f))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(STextBlock).Text_Lambda([this] { return Title; }).Font(Font("Bold", 14)).ColorAndOpacity(ConsoleText)
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(STextBlock)
				.Text_Lambda([this] { return Detail; })
				.Visibility_Lambda([this] { return Detail.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
				.Font(Font("Regular", 10))
				.ColorAndOpacity(ConsoleLabel)
			]
		]
	];
}

void SCameraToast::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	Age += InDeltaTime;
}

void SCameraToast::Show(const FText& InTitle, const FText& InDetail)
{
	Title = InTitle;
	Detail = InDetail;
	Age = 0.0f;
}
