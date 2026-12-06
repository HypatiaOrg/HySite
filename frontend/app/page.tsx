import {Inter} from "next/font/google";
import Link from "next/link";
import Image from "next/image";
import {getHomeData} from "@/lib/api.server";
import {DEBUG} from "@/lib/config";
import hypatiaLogo from "@/public/hypatialogo2.png";
import {AbundancesHist} from "@/components/AbundancesHistogram";
import {linkStyle} from "@/components/Text";
import {scatterURL, helpURL, aboutURL, creditsURL, apiPageURL} from "@/lib/urls";

// rendered when requested, not when the site is built: the counts need a running API
export const dynamic = "force-dynamic";

const homeGrid = "bg-white grid grid-cols-16";
const paragraphStyle = "text-hygrey col-span-14 col-start-2 indent-12 pt-4 text-lg md:text-xl";

// the home page has its own design and typeface; the other pages look like the web2py site (app/globals.css)
const inter = Inter({subsets: ["latin"]});

export default async function Home() {
    const counts = await getHomeData();
    if (DEBUG) {
        console.log("Home page counts:", counts);
    }
    return (
        <div className={inter.className}>
            {/* -mt-5 undoes the menu bar's 20px bottom margin (components/Menu.tsx, Bootstrap's .navbar), which
                every other page keeps: the web2py home page's own layout sets the navbar's margin-bottom to 0 so
                its jumbotron meets the bar, and this hero does the same */}
            <div className="-mt-5 px-8 bg-radial-[at_50%_75%] from-yellow-400 via-yellow-200 to-hypurple to-90%">
                <div className="max-w-6xl mx-auto py-4 w-full md:flex flex-row md:items-center gap-20">
                    <div className="flex flex-row justify-center items-center">
                        <Image src={hypatiaLogo} width="350" height="350" alt="Hypatia Catalog Logo" />
                    </div>
                    <div className="flex flex-col items-center text-center md:justify-center md:items-start md:text-left">
                        <h1 className="text-6xl font-bold text-hypurple">Hypatia Catalog</h1>
                        <h2 className="text-xl lg:text-3xl  font-semibold text-hyred pt-0 lg:pt-1.5">
                            Explore stellar abundance data:
                        </h2>
                        <ul className="list-inside list-inline ml-4 text-lg lg:text-2xl pt-0 lg:pt-1.5 lg:space-y-1.5">
                            <li>
                                <b> {counts["stars"].toLocaleString()} </b> stars,
                            </li>
                            <li>
                                <b> {counts["stars_with_planets"].toLocaleString()} </b> planet hosts,{" "}
                            </li>
                            <li>
                                <b> {counts["stars_multistar"].toLocaleString()} </b> stars in multistellar
                                systems,{" "}
                            </li>
                            <li>
                                <b> {counts["elements"].toLocaleString()} </b> elements and species,{" "}
                            </li>
                            <li>
                                <b> {counts["catalogs"].toLocaleString()} </b> catalogs, and{" "}
                            </li>
                            <li>
                                <b> {counts["abundances"].toLocaleString()} </b> total abundance measurements.{" "}
                            </li>
                        </ul>
                        <div className="text-hyred  border-hyred border-solid border-2 rounded-lg p-4 mt-4 text-2xl hover:bg-hygrey hover:border-hypurple hover:text-hyyellow">
                            <Link href={scatterURL}>Get Started »</Link>
                        </div>
                    </div>
                </div>
            </div>
            <div className={homeGrid}>
                <div className={paragraphStyle}>
                    The Hypatia Catalog is a multidimensional, amalgamate dataset comprised of stellar elemental
                    abundance measurements for FGKM-type stars within 500 pc of the Sun and all exoplanet host stars
                    regardless of distance. All stellar abundances have been carefully selected from literature sources
                    that measured [Fe/H] and at least one other element. The Hypatia Catalog features an interactive
                    table and multiple plotting interfaces that allow easy access and exploration of data within the
                    Hypatia Catalog. In addition, stellar properties and planetary properties, where applicable, have
                    been made available. Data can be downloaded either through the website or through the terminal via
                    <Link href={apiPageURL} className={linkStyle}>
                        our API
                    </Link>
                    for use in external plotting routines and data analysis.
                </div>
                <p className={paragraphStyle}>
                    Help and documentation about the plots, tables, and advanced controls within the Hypatia Catalog can
                    be found on the
                    <Link href={helpURL} className={linkStyle}>
                        {" "}
                        Help{" "}
                    </Link>
                    page in the top right corner. More detailed information about the data, properties, individual
                    literature sources, and decisions within the Hypatia Catalog are featured on the
                    <Link href={aboutURL} className={linkStyle}>
                        {" "}
                        About{" "}
                    </Link>
                    page. Thank yous and acknowledgments to be included in published papers can be found under
                    <Link href={creditsURL} className={linkStyle}>
                        {" "}
                        Acknowledgements
                    </Link>
                    . Finally, for any website or data updates, issues, or corrections, please email
                    <Link href="mailto:hypatiacatalog@gmail.com" className={linkStyle}>
                        {" "}
                        hypatiacatalog@gmail.com
                    </Link>
                    .
                </p>
                <br />
                <p className={paragraphStyle}>
                    A detailed description of the Hypatia Catalog can be found in
                    <Link href="http://adsabs.harvard.edu/abs/2014AJ....148...54H" className={linkStyle}>
                        {" "}
                        Hinkel et al. (2014)
                    </Link>
                    . The Hypatia Catalog will continue to be routinely updated in order to incorporate the most recent
                    stellar abundance data published within the literature.
                </p>
            </div>
            <div>
                <div className="relative h-[28rem] w-full">
                    <AbundancesHist />
                </div>
                <div className={homeGrid}>
                    <p className="text-hyblue bg-hypurple col-span-14 col-start-2 indent-12 pt-2 pl-6 pr-6 pl:4">
                        Number of stars for which each element abundance has been measured as of June 2022. Every star
                        in the Hypatia Catalog has at least [Fe/H] and one other element.
                    </p>
                </div>
            </div>
        </div>
    );
}
