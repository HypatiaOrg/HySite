"use client"; // This component needs to be a Client Component

import {useState} from "react";
import Image, {StaticImageData} from "next/image";
import backupAbundanceHistogram from "@/public/abundances_default.png";
import {abundancesPlotURL} from "@/lib/config";

// The histogram of the elements on the home page. The box is 28rem tall and as wide as the page: a narrow
// window squeezes the plot sideways (the owner's choice, 2026-12-06), but a wide one does not stretch it
// past its own proportions: the box is capped at the width the plot's aspect ratio gives for its height,
// and sits in the middle.
export function AbundancesHist() {
    // the plot the API drew when it started, served by nginx; the bundled copy if that is missing
    const [currentSrc, setCurrentSrc] = useState<string | StaticImageData>(abundancesPlotURL);
    // the loaded plot's width over its height; the box is unbounded until the plot has loaded
    const [aspect, setAspect] = useState<number | null>(null);

    const handleError = () => {
        setCurrentSrc(backupAbundanceHistogram);
    };

    return (
        <div
            className="relative mx-auto h-[28rem] w-full"
            style={aspect ? {maxWidth: `calc(28rem * ${aspect})`} : undefined}
        >
            <Image
                src={currentSrc}
                fill={true}
                // the plot is not on this server, so the image optimizer could not fetch it
                unoptimized={true}
                onError={handleError}
                onLoad={(event) => {
                    const image = event.currentTarget;
                    if (image.naturalHeight > 0) setAspect(image.naturalWidth / image.naturalHeight);
                }}
                alt="Histogram of the element abundances in the Hypatia Catalog and the number of stars for which each element has been measured."
            />
        </div>
    );
}
