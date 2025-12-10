FROM python:3.12-slim

# Some metadata
LABEL base_image="python:3.12-slim"
LABEL version=""
LABEL software=""
LABEL software.version=""
LABEL about.summary=""
LABEL about.home=""
LABEL about.documentation=""
LABEL about.license_file=""
LABEL about.tags="Proteomics"
LABEL maintainer="Joshua Beale <jbeale2023@gmail.com>"

ENV DEBIAN_FRONTEND=noninteractive

# Update package lists and ensure package versions are up to date, Install necessary packages
RUN apt-get update -y && \
    apt-get install -y --no-install-recommends \
	openjdk-21-jre \
	unzip \
	wget && \
    rm -rf /var/lib/apt/lists/*

# Download and install xiSearch
RUN wget --no-check-certificate https://www.rappsilberlab.org/wp-content/uploads/2025/12/xiSEARCH_1.8.11.zip && \
unzip xiSEARCH_1.8.11.zip -d /usr/ && rm xiSEARCH_1.8.11.zip

### BEGIN TEMPORARY SECTION
# NOTE: This block of installs is only necessary while this container needs a standalone ThermoRawFileParser installation
RUN wget https://packages.microsoft.com/config/ubuntu/22.04/packages-microsoft-prod.deb && \
    dpkg -i packages-microsoft-prod.deb && rm packages-microsoft-prod.deb && apt-get update -y
RUN apt-get install -y --no-install-recommends \
	dotnet-sdk-8.0 && \
    rm -rf /var/lib/apt/lists/*

RUN wget --no-check-certificate https://github.com/CompOmics/ThermoRawFileParser/releases/download/v.2.0.0-dev/ThermoRawFileParser-v.2.0.0-dev-linux.zip && \
mkdir /usr/ThermoRawFileParser && \
unzip ThermoRawFileParser-v.2.0.0-dev-linux.zip -d /usr/ThermoRawFileParser && rm ThermoRawFileParser-v.2.0.0-dev-linux.zip
### END TEMPORARY SECTION

# Remove unnecessary packages
RUN apt-get remove -y wget unzip && apt-get autoremove -y && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy python scripts over
COPY . /usr/pycross
RUN pip install -r /usr/pycross/requirements.txt

WORKDIR /data/
